"""First-run data: the courts, the membership plans and the staff logins. Nothing else: the real site
starts empty and fills up with real customers."""
from datetime import timedelta

from . import clock, config


def seed(c):
    if c.execute("SELECT COUNT(*) FROM courts").fetchone()[0]:
        return
    from .auth import hash_password

    c.executemany("INSERT INTO courts(id,sport,name) VALUES(?,?,?)", config.COURTS)
    ensure_plans(c)  # the sport memberships (config.SPORT_PLANS)
    now = clock.fmt(clock.now())
    c.execute(
        "INSERT INTO users(name,phone,is_admin,role,password_hash,created_at) VALUES(?,?,1,'admin',?,?)",
        ("NetRush Admin", config.ADMIN_PHONE, hash_password(config.ADMIN_PASSWORD), now),
    )


ONLINE_PLAN = "Monthly Membership (online)"   # the old all-courts plan: no longer sold, kept for history


def ensure_plans(c):
    """The sport memberships on sale, with prices from the settings. Plans that aren't on the list any more
    are kept (old memberships point at them) but marked inactive, so they're no longer sold or shown."""
    names = []
    for name, sport, price in config.SPORT_PLANS:
        names.append(name)
        row = c.execute("SELECT id FROM plans WHERE name=?", (name,)).fetchone()
        if row:
            c.execute("UPDATE plans SET price=?, sport=?, duration_days=30, active=1 WHERE id=?", (price, sport, row[0]))
        else:
            c.execute("INSERT INTO plans(name,sport,duration_days,price,active) VALUES(?,?,30,?,1)", (name, sport, price))
    marks = ",".join("?" * len(names))
    c.execute(f"UPDATE plans SET active=0 WHERE name NOT IN ({marks})", names)


def ensure_reception(c):
    """One receptionist login out of the box (the admin can add more in the panel)."""
    if c.execute("SELECT 1 FROM users WHERE role='reception'").fetchone():
        return
    if c.execute("SELECT 1 FROM users WHERE phone=?", (config.RECEPTION_PHONE,)).fetchone():
        return
    from .auth import hash_password
    c.execute("INSERT INTO users(name,phone,role,password_hash,created_at) VALUES('Reception',?,'reception',?,?)",
              (config.RECEPTION_PHONE, hash_password(config.RECEPTION_PASSWORD), clock.fmt(clock.now())))


def online_plan_id():
    from . import db
    r = db.one("SELECT id FROM plans WHERE name=?", ONLINE_PLAN)
    return r and r["id"]
