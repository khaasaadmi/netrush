"""Invoices for memberships, club memberships and academy fees.

One invoice per sale (new or renewal). Payments against it, at the desk (cash / UPI QR / card, in full or in parts)
or online through Razorpay, are the payments rows with the same kind and ref_id, so the balance is always
`amount - paid`. The member opens it from a private link (number + secret) sent on WhatsApp and listed in their
portal; it prints to a PDF from the browser.
"""
import hmac
import secrets

from . import clock, config, db, payments


def url(inv):
    return f"{config.PUBLIC_URL}/invoice?n={inv['number']}&k={inv['secret']}"


def create(kind, ref_id, user_id, description, amount, period_from=None, period_to=None, discount=0, staff=None):
    year = clock.today().year
    with db.tx() as c:
        n = c.execute("SELECT COUNT(*) FROM invoices WHERE number LIKE ?", (f"{config.INVOICE_PREFIX}-{year}-%",)).fetchone()[0]
        number = f"{config.INVOICE_PREFIX}-{year}-{n + 1:04d}"
        iid = c.execute(
            "INSERT INTO invoices(number,user_id,kind,ref_id,description,period_from,period_to,amount,discount,created_at,"
            "created_by,secret) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (number, user_id, kind, ref_id, description, period_from, period_to, int(amount), int(discount),
             clock.fmt(clock.now()), staff, secrets.token_urlsafe(12))).lastrowid
    return get(iid)


def get(iid):
    inv = db.one("SELECT * FROM invoices WHERE id=?", iid)
    return _with_totals(inv) if inv else None


def for_ref(kind, ref_id):
    inv = db.one("SELECT * FROM invoices WHERE kind=? AND ref_id=? ORDER BY id DESC LIMIT 1", kind, ref_id)
    return _with_totals(inv) if inv else None


def by_link(number, secret):
    inv = db.one("SELECT * FROM invoices WHERE number=?", (number or "").strip())
    if not inv or not hmac.compare_digest(inv["secret"], secret or ""):
        return None
    return _with_totals(inv)


def for_user(user_id):
    return [_with_totals(i) for i in db.all_("SELECT * FROM invoices WHERE user_id=? ORDER BY id DESC", user_id)]


def _with_totals(inv):
    paid = payments.paid_total(inv["kind"], inv["ref_id"])
    inv["paid"] = paid
    inv["balance"] = max(0, inv["amount"] - paid)
    inv["status"] = "paid" if inv["balance"] == 0 else ("part-paid" if paid else "due")
    inv["url"] = url(inv)
    return inv


def public(inv):
    """Everything the invoice page shows."""
    u = db.one("SELECT name, phone, email FROM users WHERE id=?", inv["user_id"])
    from .auth import member_id
    pays = db.all_("SELECT paid_at, amount, method, provider FROM payments WHERE kind=? AND ref_id=? AND status='paid' "
                   "ORDER BY paid_at", inv["kind"], inv["ref_id"])
    return {
        "number": inv["number"], "date": inv["created_at"][:10], "description": inv["description"],
        "period_from": inv["period_from"], "period_to": inv["period_to"],
        "amount": inv["amount"], "discount": inv["discount"], "gross": inv["amount"] + inv["discount"],
        "paid": inv["paid"], "balance": inv["balance"], "status": inv["status"],
        "payments": [{"date": p["paid_at"][:10], "amount": p["amount"],
                      "method": "Online (Razorpay)" if p["provider"] == "razorpay" else
                      {"cash": "Cash", "upi": "UPI", "card": "Card", "credit": "Referral credit"}.get(p["method"], p["method"])}
                     for p in pays],
        "customer": {"name": u["name"], "phone": u["phone"], "email": u["email"], "member_id": member_id(inv["user_id"])},
        "seller": {"name": config.INVOICE_NAME, "address": config.ARENA_ADDRESS, "phone": config.ARENA_PHONE,
                   "gstin": config.INVOICE_GSTIN or None, "web": config.PUBLIC_URL},
    }
