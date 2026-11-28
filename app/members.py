"""Members, academy players, their status page, and the expiry reminders."""
from datetime import date as Date, timedelta

import json

from . import access, club, clock, config, db, invoices, notify, payments, seed


class MemberError(Exception):
    pass


WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# ---------------------------------------------------------------- status (portal)

def _state(end_date, today):
    left = (Date.fromisoformat(end_date) - today).days
    if left < 0:
        return "expired", left
    if left <= max(config.REMINDER_DAYS):
        return "expiring", left
    return "active", left


def status(user_id):
    today = clock.today()
    u = db.one("SELECT id,name,phone,email,sms_opt,wa_opt,lock_user_id,lock_enabled,guardian_name "
               "FROM users WHERE id=?", user_id)
    ms = db.all_("SELECT m.*, p.name AS plan, p.sport FROM memberships m JOIN plans p ON p.id=m.plan_id "
                 "WHERE m.user_id=? AND m.status='active' ORDER BY m.end_date DESC", user_id)
    for m in ms:
        m["state"], m["days_left"] = _state(m["end_date"], today)
        if m["start_date"] > today.isoformat():
            m["state"] = "upcoming"
    academy = db.all_(
        "SELECT e.*, b.name AS batch, b.coach, b.weekdays, b.start_time, b.end_time, b.monthly_fee "
        "FROM academy_enrollments e JOIN academy_batches b ON b.id=e.batch_id "
        "WHERE e.user_id=? AND e.status='active'", user_id)
    since = (today - timedelta(days=30)).isoformat()
    for a in academy:
        a["fee_state"], a["fee_days_left"] = _state(a["fee_paid_until"], today)
        a["days"] = ", ".join(WEEKDAYS[int(d)] for d in a["weekdays"].split(","))
        joined = Date.fromisoformat(a["created_at"][:10])
        a["sessions_30d"] = _sessions_scheduled(a["weekdays"], max(joined, today - timedelta(days=30)), today)
    attended = db.one("SELECT COUNT(DISTINCT substr(at,1,10)) AS n FROM access_events "
                      "WHERE user_id=? AND granted=1 AND method IN ('fingerprint','face') AND at>=?", user_id, since)["n"]
    from . import bookings as bk
    bookings = db.all_("SELECT b.*, c.name AS court FROM bookings b "
                       "JOIN courts c ON c.id=b.court_id WHERE b.phone=? AND b.end>=? AND (b.status='confirmed' "
                       "OR (b.status='reserved' AND b.hold_until > '" + clock.fmt(clock.now()) + "')) "
                       "ORDER BY b.start LIMIT 10", u["phone"], clock.fmt(clock.now()))
    for b in bookings:
        b["cancel"] = bk.refund_quote(b, "customer")
        b["balance"] = bk.balance(b)
    entries = db.all_("SELECT at, method, granted FROM access_events WHERE user_id=? ORDER BY at DESC LIMIT 10",
                      user_id)
    until = access.entitlement(user_id)
    from .auth import member_id
    u["member_id"] = member_id(u["id"])
    login = db.one("SELECT username, password_hash IS NOT NULL AS has_pw, must_change_pw FROM users WHERE id=?", user_id)
    u["username"], u["has_login"], u["must_change_pw"] = login["username"], bool(login["has_pw"]), login["must_change_pw"]
    return {
        "user": u,
        "memberships": ms,
        "academy": academy,
        "days_attended_30d": attended,
        "fingerprint": {"enrolled": bool(u["lock_user_id"]), "active": bool(until), "until": until,
                        "door": bool(access.door_access(user_id))},
        "upcoming_bookings": bookings,
        "recent_entries": entries,
        "referral": referral_summary(user_id),
        "membership_offer": _offer(user_id),
        "invoices": [{k: i[k] for k in ("number", "description", "amount", "paid", "balance", "status", "url",
                                        "created_at", "period_from", "period_to")} for i in invoices.for_user(user_id)],
        "refund_policy": bk.refund_policy_text(),
        "club": club.usage(user_id),
    }


def _sessions_scheduled(weekdays, frm, to):
    days = {int(d) for d in weekdays.split(",")}
    n, d = 0, frm
    while d <= to:
        n += d.weekday() in days
        d += timedelta(days=1)
    return n


# ---------------------------------------------------------------- admin operations

def upsert_person(name, phone, email=None, lock_user_id=None, guardian_name=None, sms_opt=1, wa_opt=1):
    from .auth import normalize_phone
    phone = normalize_phone(phone)
    if not (name or "").strip():
        raise MemberError("Name is required")
    existing = db.one("SELECT id FROM users WHERE phone=?", phone)
    c = db.conn()
    if existing:
        c.execute("UPDATE users SET name=?, email=?, lock_user_id=?, guardian_name=?, sms_opt=?, wa_opt=? WHERE id=?",
                  (name.strip(), email, lock_user_id or None, guardian_name, int(sms_opt), int(wa_opt),
                   existing["id"]))
        uid = existing["id"]
    else:
        uid = c.execute("INSERT INTO users(name,phone,email,lock_user_id,guardian_name,sms_opt,wa_opt,created_at) "
                        "VALUES(?,?,?,?,?,?,?,?)",
                        (name.strip(), phone, email, lock_user_id or None, guardian_name, int(sms_opt), int(wa_opt),
                         clock.fmt(clock.now()))).lastrowid
    # Claim any bookings made with this phone before they were registered.
    c.execute("UPDATE bookings SET user_id=? WHERE phone=? AND user_id IS NULL", (uid, phone))
    access.sync_member_access()
    return uid


def _next_start(user_id):
    """A renewal starts the day after the current plan ends, so paying early never loses days."""
    today = clock.today()
    cur = db.one("SELECT MAX(end_date) AS e FROM memberships WHERE user_id=? AND status='active' AND end_date>=?",
                 user_id, today.isoformat())["e"]
    return Date.fromisoformat(cur) + timedelta(days=1) if cur else today


def _insert_membership(c, user_id, plan, months):
    start = _next_start(user_id)
    end = start + timedelta(days=plan["duration_days"] * months - 1)
    return c.execute("INSERT INTO memberships(user_id,plan_id,start_date,end_date,created_at) VALUES(?,?,?,?,?)",
                     (user_id, plan["id"], start.isoformat(), end.isoformat(), clock.fmt(clock.now()))).lastrowid


# ---------------------------------------------------------------- referrals

def referral_code(user_id):
    from .auth import member_id
    return member_id(user_id)


def set_referrer(user_id, code):
    """Record who referred this person. Only before their first membership, only once, never themselves,
    and the referrer must be (or have been) a member."""
    import re
    m = re.fullmatch(r"\s*nr-?\s*0*(\d+)\s*", code or "", re.I)
    if not m:
        raise MemberError("That referral code doesn't look right. It looks like NR-0012.")
    ref_id = int(m.group(1))
    u = db.one("SELECT id, referred_by FROM users WHERE id=?", user_id)
    if ref_id == user_id:
        raise MemberError("You can't refer yourself")
    if u["referred_by"]:
        raise MemberError("A referral code is already saved on this account")
    if db.one("SELECT 1 AS x FROM memberships WHERE user_id=?", user_id):
        raise MemberError("Referral codes are for new members joining for the first time")
    r = db.one("SELECT id, name FROM users WHERE id=? AND role IS NULL", ref_id)
    if not r or not db.one("SELECT 1 AS x FROM memberships WHERE user_id=?", ref_id):
        raise MemberError("No member found with that referral code")
    db.conn().execute("UPDATE users SET referred_by=? WHERE id=?", (ref_id, user_id))
    return r["name"]


def _reward_referrer(user_id):
    """Called after a membership is created. Credits the referrer once, on the friend's first membership."""
    u = db.one("SELECT id, name, referred_by, referral_rewarded FROM users WHERE id=?", user_id)
    if not u["referred_by"] or u["referral_rewarded"] or not config.REFERRAL_REWARD:
        return
    cur = db.conn().execute("UPDATE users SET referral_rewarded=1 WHERE id=? AND referral_rewarded=0", (user_id,))
    if cur.rowcount != 1:
        return
    db.conn().execute("UPDATE users SET credit=credit+? WHERE id=?", (config.REFERRAL_REWARD, u["referred_by"]))
    r = db.one("SELECT name, phone, credit FROM users WHERE id=?", u["referred_by"])
    notify.send("referral_reward", r["phone"], {
        "name": r["name"].split()[0], "friend": u["name"].split()[0], "amount": f"Rs {config.REFERRAL_REWARD}",
        "credit": f"Rs {r['credit']}"}, dedupe_key=f"referral:{user_id}")


def _use_credit(user_id, amount):
    if amount:
        db.conn().execute("UPDATE users SET credit=MAX(0, credit-?) WHERE id=?", (amount, user_id))


def referral_summary(user_id):
    u = db.one("SELECT credit, referred_by FROM users WHERE id=?", user_id)
    friends = db.all_("SELECT name, referral_rewarded FROM users WHERE referred_by=? ORDER BY id DESC", user_id)
    by = u["referred_by"] and db.one("SELECT name FROM users WHERE id=?", u["referred_by"])
    is_member = bool(db.one("SELECT 1 AS x FROM memberships WHERE user_id=?", user_id))
    return {"code": referral_code(user_id), "reward": config.REFERRAL_REWARD, "credit": u["credit"],
            "link": f"{config.PUBLIC_URL}/portal?ref={referral_code(user_id)}",
            "friends": [{"name": f["name"].split()[0], "joined": bool(f["referral_rewarded"])} for f in friends],
            "earned": sum(1 for f in friends if f["referral_rewarded"]) * config.REFERRAL_REWARD,
            "referred_by": by and by["name"], "can_share": is_member,
            "can_enter_code": not is_member and not u["referred_by"]}


def _nice(d):
    return Date.fromisoformat(d).strftime("%d %b %Y") if d else ""


def _received(received, due):
    """What the desk actually took now: the full amount unless they typed a smaller one (a part payment)."""
    got = due if received in (None, "") else int(received)
    if not 0 <= got <= due:
        raise MemberError(f"Amount received should be between 0 and {due}")
    return got


def onboard(user_id, plan_name, valid_until, link=None):
    """After a sale or an import. A person without a login gets one: their member ID and a temporary password
    on WhatsApp, with the login link and their invoice. Someone who already has a login gets a renewal note.
    Returns the temporary password (shown once at the desk too, in case WhatsApp is down), or None."""
    from .auth import issue_member_login, member_id
    u = db.one("SELECT id, name, phone, password_hash FROM users WHERE id=?", user_id)
    first = u["name"].split()[0]
    link = link or f"{config.PUBLIC_URL}/portal"
    if not u["password_hash"]:
        pw = issue_member_login(user_id)
        notify.send("member_welcome", u["phone"], {
            "name": first, "member_id": member_id(user_id), "password": pw, "plan": plan_name,
            "valid_until": _nice(valid_until), "login_url": f"{config.PUBLIC_URL}/portal", "account_url": link})
        return pw
    notify.send("membership_renewed", u["phone"], {"name": first, "plan": plan_name, "valid_until": _nice(valid_until),
                                                    "invoice_url": link})
    return None


def add_membership(user_id, plan_id, months=1, staff=None, method="cash", received=None):
    """Sold at the desk, new or renewal. `received` is what was taken now (a part payment leaves a balance to
    collect later). Referral credit is taken off first. Creates the invoice and sends the WhatsApp message."""
    plan = db.one("SELECT * FROM plans WHERE id=?", plan_id)
    if not plan:
        raise MemberError("Unknown plan")
    months = int(months)
    if not 1 <= months <= 12:
        raise MemberError("1 to 12 months")
    u = db.one("SELECT phone, credit FROM users WHERE id=?", user_id)
    total = plan["price"] * months
    credit_used = min(u["credit"], total)
    got = _received(received, total - credit_used)
    with db.tx() as c:
        mid = _insert_membership(c, user_id, plan, months)
        c.execute("UPDATE memberships SET price=? WHERE id=?", (total, mid))
    if got or not (total - credit_used):
        payments.record_desk("membership", mid, got, u["phone"], user_id, staff or "desk",
                             {"months": months, "credit_used": credit_used}, method=method if got else "credit")
    _use_credit(user_id, credit_used)
    _reward_referrer(user_id)
    access.sync_member_access()
    m = db.one("SELECT * FROM memberships WHERE id=?", mid)
    inv = invoices.create("membership", mid, user_id, f"{plan['name']}, {months} month{'s' if months > 1 else ''}",
                          total - credit_used, m["start_date"], m["end_date"], credit_used, staff)
    pw = onboard(user_id, plan["name"], m["end_date"], inv["url"])
    return {**m, "credit_used": credit_used, "paid": got, "balance": inv["balance"], "invoice": inv["number"],
            "temp_password": pw}


def import_member(user_id, plan_id, valid_until, staff=None):
    """Launch day: a member who already paid before the new system. Their plan runs from today to the renewal
    date the desk enters; nothing is charged. They get their login on WhatsApp like a new member."""
    plan = db.one("SELECT * FROM plans WHERE id=?", plan_id)
    if not plan:
        raise MemberError("Unknown plan")
    try:
        until = Date.fromisoformat(valid_until)
    except (TypeError, ValueError):
        raise MemberError("Enter the date their current plan ends")
    if until < clock.today():
        raise MemberError("That date has passed. Sell them a new plan instead.")
    mid = db.conn().execute("INSERT INTO memberships(user_id,plan_id,start_date,end_date,created_at,price) "
                            "VALUES(?,?,?,?,?,0)", (user_id, plan["id"], clock.today().isoformat(), until.isoformat(),
                                                   clock.fmt(clock.now()))).lastrowid
    access.sync_member_access()
    return {**db.one("SELECT * FROM memberships WHERE id=?", mid), "temp_password": onboard(user_id, plan["name"],
                                                                                            until.isoformat())}


def _current_plan(user_id):
    """The plan a member renews online: their latest one, if it's still on sale."""
    return db.one("SELECT p.* FROM memberships m JOIN plans p ON p.id=m.plan_id WHERE m.user_id=? AND p.active=1 "
                  "ORDER BY m.end_date DESC LIMIT 1", user_id)


def _offer(user_id):
    p = _current_plan(user_id)
    if not p:
        return None
    return {"plan_id": p["id"], "plan": p["name"], "monthly": p["price"], "months": config.MEMBERSHIP_MONTH_OPTIONS,
            "starts": _next_start(user_id).isoformat()}


def order_membership(user_id, months):
    """Portal: renew their current plan online for 1, 3 or 6 months."""
    months = int(months)
    if months not in config.MEMBERSHIP_MONTH_OPTIONS:
        raise MemberError("Pick one of the offered durations")
    plan = _current_plan(user_id)
    if not plan:
        raise MemberError("New memberships are set up at the reception. Online payment is for renewals.")
    u = db.one("SELECT id, phone, credit FROM users WHERE id=?", user_id)
    total = plan["price"] * months
    credit_used = min(u["credit"], total)
    meta = {"months": months, "credit_used": credit_used, "plan_id": plan["id"]}
    if total - credit_used == 0:  # fully covered by referral credit: nothing to send to the gateway
        p = payments.record_desk("membership", None, 0, u["phone"], user_id, "credit", meta, method="credit")
        complete_membership(p)
        return {"redirect": "/portal?paid=1", "amount": 0, "credit_used": credit_used}
    if not config.ONLINE_PAY:
        raise MemberError("Online payment isn't available yet. Please pay at the reception or call "
                          f"{config.ARENA_PHONE}.")
    out = payments.create_order("membership", total - credit_used, f"MEM-{user_id}", u["phone"], user_id, meta=meta)
    return {**out, "credit_used": credit_used}


def complete_membership(p):
    """Payment for a membership has been verified (checkout or webhook): create it, exactly once."""
    meta = json.loads(p["meta"] or "{}")
    plan = db.one("SELECT * FROM plans WHERE id=?", meta.get("plan_id") or seed.online_plan_id())
    months = meta.get("months", 1)
    with db.tx() as c:
        row = c.execute("SELECT ref_id FROM payments WHERE id=?", (p["id"],)).fetchone()
        if row["ref_id"]:
            return db.one("SELECT * FROM memberships WHERE id=?", row["ref_id"])  # already fulfilled
        mid = _insert_membership(c, p["user_id"], plan, months)
        c.execute("UPDATE memberships SET price=? WHERE id=?", (plan["price"] * months, mid))
        c.execute("UPDATE payments SET ref_id=? WHERE id=?", (mid, p["id"]))
    _use_credit(p["user_id"], meta.get("credit_used", 0))
    _reward_referrer(p["user_id"])
    access.sync_member_access()
    m = db.one("SELECT * FROM memberships WHERE id=?", mid)
    inv = invoices.create("membership", mid, p["user_id"], f"{plan['name']}, {months} month{'s' if months > 1 else ''}",
                          p["amount"], m["start_date"], m["end_date"], meta.get("credit_used", 0), "online")
    onboard(p["user_id"], plan["name"], m["end_date"], inv["url"])
    return m


def collect(kind, ref_id, amount, staff, method="cash"):
    """The desk collects (part of) the balance on a membership, club or academy invoice."""
    inv = invoices.for_ref(kind, ref_id)
    if not inv:
        raise MemberError("No invoice found for that")
    amount = int(amount or 0)
    if not 0 < amount <= inv["balance"]:
        raise MemberError(f"Amount should be between 1 and the balance of {inv['balance']}")
    u = db.one("SELECT name, phone FROM users WHERE id=?", inv["user_id"])
    payments.record_desk(kind, ref_id, amount, u["phone"], inv["user_id"], staff, {"invoice": inv["number"]},
                         method=method)
    inv = invoices.get(inv["id"])
    notify.send("payment_received", u["phone"], {
        "name": u["name"].split()[0], "amount": f"Rs {amount}", "what": inv["description"],
        "balance": f"Rs {inv['balance']}", "invoice_url": inv["url"]})
    return inv


def enroll(user_id, batch_id, level=None, months=1, staff=None, method="cash", received=None):
    b = db.one("SELECT id, name, monthly_fee FROM academy_batches WHERE id=?", batch_id)
    if not b:
        raise MemberError("Unknown batch")
    months = int(months)
    got = _received(received, b["monthly_fee"] * months)
    until = clock.today() + timedelta(days=30 * months - 1)
    eid = db.conn().execute("INSERT INTO academy_enrollments(user_id,batch_id,level,fee_paid_until,created_at) "
                            "VALUES(?,?,?,?,?)", (user_id, batch_id, level, until.isoformat(),
                                                  clock.fmt(clock.now()))).lastrowid
    _record_fee(eid, months, staff, method, got)
    access.sync_member_access()
    inv = invoices.create("academy", eid, user_id, f"Academy: {b['name']}, {months} month{'s' if months > 1 else ''}",
                          b["monthly_fee"] * months, clock.today().isoformat(), until.isoformat(), 0, staff)
    pw = onboard(user_id, f"academy place ({b['name']})", until.isoformat(), inv["url"])
    return {**db.one("SELECT * FROM academy_enrollments WHERE id=?", eid), "temp_password": pw,
            "balance": inv["balance"], "invoice": inv["number"]}


def _record_fee(enrollment_id, months, staff, method="cash", amount=None):
    e = db.one("SELECT e.user_id, u.phone, b.monthly_fee FROM academy_enrollments e JOIN users u ON u.id=e.user_id "
               "JOIN academy_batches b ON b.id=e.batch_id WHERE e.id=?", enrollment_id)
    amount = e["monthly_fee"] * months if amount is None else amount
    if amount:
        payments.record_desk("academy", enrollment_id, amount, e["phone"], e["user_id"],
                             staff or "desk", {"months": months}, method=method)


def pay_academy_fee(enrollment_id, months=1, staff=None, method="cash", received=None):
    e = db.one("SELECT e.*, b.name AS batch, b.monthly_fee FROM academy_enrollments e "
               "JOIN academy_batches b ON b.id=e.batch_id WHERE e.id=?", enrollment_id)
    if not e:
        raise MemberError("Unknown enrollment")
    months = int(months)
    got = _received(received, e["monthly_fee"] * months)
    base = max(Date.fromisoformat(e["fee_paid_until"]), clock.today() - timedelta(days=1))
    until = base + timedelta(days=30 * months)
    db.conn().execute("UPDATE academy_enrollments SET fee_paid_until=? WHERE id=?", (until.isoformat(), enrollment_id))
    _record_fee(enrollment_id, months, staff, method, got)
    access.sync_member_access()
    inv = invoices.create("academy", enrollment_id, e["user_id"],
                          f"Academy: {e['batch']}, {months} month{'s' if months > 1 else ''}", e["monthly_fee"] * months,
                          (base + timedelta(days=1)).isoformat(), until.isoformat(), 0, staff)
    onboard(e["user_id"], f"academy place ({e['batch']})", until.isoformat(), inv["url"])
    return until.isoformat()


# ---------------------------------------------------------------- reminders

def _when(days_left):
    return "ends today" if days_left == 0 else ("ends tomorrow" if days_left == 1 else f"ends in {days_left} days")


def _bucket(days_left):
    """Which reminder a plan with `days_left` is due for. With REMINDER_DAYS=7,0: 1–7 days → the
    7-day reminder, 0 → last-day. Using a range (not ==7) means a day of downtime delays a
    reminder instead of skipping it; the dedupe key still limits it to one per bucket."""
    ths = sorted(config.REMINDER_DAYS, reverse=True)
    for i, th in enumerate(ths):
        lower = ths[i + 1] if i + 1 < len(ths) else -1
        if lower < days_left <= th:
            return th
    return None


def _remind(phone, name, plan, end_date, left, key):
    if left == 0:
        return notify.send("membership_last_day", phone, {"name": name.split()[0], "plan": plan,
                                                          "renew_url": f"{config.PUBLIC_URL}/portal"}, dedupe_key=key)
    return notify.send("membership_reminder", phone, {"name": name.split()[0], "plan": plan,
                                                      "end_date": _nice(end_date), "when": _when(left)}, dedupe_key=key)


def send_reminders():
    today = clock.today()
    horizon = (today + timedelta(days=max(config.REMINDER_DAYS))).isoformat()
    sent = []
    for m in db.all_(
        "SELECT m.id, m.user_id, m.end_date, p.name AS plan, u.name, u.phone FROM memberships m "
        "JOIN plans p ON p.id=m.plan_id JOIN users u ON u.id=m.user_id "
        "WHERE m.status='active' AND m.end_date BETWEEN ? AND ? AND m.start_date<=?",
        today.isoformat(), horizon, today.isoformat()):
        # Already renewed (a later plan exists)? Then this isn't really expiring — stay quiet.
        if db.one("SELECT 1 AS x FROM memberships WHERE user_id=? AND status='active' AND end_date>?",
                  m["user_id"], m["end_date"]):
            continue
        left = (Date.fromisoformat(m["end_date"]) - today).days
        b = _bucket(left)
        if b is None:
            continue
        r = _remind(m["phone"], m["name"], m["plan"], m["end_date"], left, f"mem:{m['id']}:{b}")
        sent.append(("membership", m["name"], b, r))
    for m in db.all_(
        "SELECT m.id, m.user_id, m.end_date, u.name, u.phone FROM club_memberships m JOIN users u ON u.id=m.user_id "
        "WHERE m.status='active' AND m.end_date BETWEEN ? AND ? AND m.start_date<=?",
        today.isoformat(), horizon, today.isoformat()):
        if db.one("SELECT 1 AS x FROM club_memberships WHERE user_id=? AND status='active' AND end_date>?",
                  m["user_id"], m["end_date"]):
            continue   # already renewed
        left = (Date.fromisoformat(m["end_date"]) - today).days
        b = _bucket(left)
        if b is None:
            continue
        r = _remind(m["phone"], m["name"], club.PLAN_NAME, m["end_date"], left, f"club:{m['id']}:{b}")
        sent.append(("club", m["name"], b, r))
    for e in db.all_(
        "SELECT e.id, e.fee_paid_until, b.name AS batch, u.name, u.phone FROM academy_enrollments e "
        "JOIN academy_batches b ON b.id=e.batch_id JOIN users u ON u.id=e.user_id "
        "WHERE e.status='active' AND e.fee_paid_until BETWEEN ? AND ?", today.isoformat(), horizon):
        left = (Date.fromisoformat(e["fee_paid_until"]) - today).days
        b = _bucket(left)
        if b is None:
            continue
        # Key includes the paid-until date: after a renewal the next cycle's reminders fire again.
        r = notify.send("academy_fee_reminder", e["phone"], {
            "name": e["name"].split()[0], "batch": e["batch"],
            "end_date": Date.fromisoformat(e["fee_paid_until"]).strftime("%d %b %Y"), "when": _when(left),
        }, dedupe_key=f"acad:{e['id']}:{e['fee_paid_until']}:{b}")
        sent.append(("academy", e["name"], b, r))
    return sent
