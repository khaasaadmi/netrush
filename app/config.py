"""All settings come from environment variables (or a .env file next to server.py).

A provider that isn't connected yet (WhatsApp, SMS, payments, lock) is simply switched off: its
messages are written to the server log and the features that need it hide themselves. Connect one
by filling in its settings; nothing else changes.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv():
    env = ROOT / ".env"
    if not env.exists() or os.environ.get("NETRUSH_NO_DOTENV"):
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def env(name, default=""):
    """A setting, or its default when missing OR left blank (so an empty ADMIN_PASSWORD= line can never
    mean "no password")."""
    v = os.environ.get(name, "").strip()
    return v if v else default


def env_int(name, default):
    return int(env(name, str(default)))


FACILITY_NAME = env("FACILITY_NAME", "NetRush")
PUBLIC_URL = env("PUBLIC_URL", "http://localhost:8000")
PORT = env_int("PORT", 8000)
DB_PATH = env("DB_PATH", str(ROOT / "data" / "netrush.db"))

# Facility clock. India has no DST, so a fixed offset avoids needing tzdata on Windows.
TZ_OFFSET_MIN = env_int("TZ_OFFSET_MIN", 330)

OPEN_HOUR = env_int("OPEN_HOUR", 6)       # first slot starts
CLOSE_HOUR = env_int("CLOSE_HOUR", 23)    # last slot ends
SLOT_MIN = env_int("SLOT_MIN", 60)
BOOKING_HORIZON_DAYS = env_int("BOOKING_HORIZON_DAYS", 14)
HOLD_MIN = env_int("HOLD_MIN", 10)        # unpaid booking holds the slot this long

# The door lock isn't installed yet. While this is 0 the system is booking-only: no door codes,
# no fingerprint sync, no door screens. Set to 1 once the lock is chosen and connected.
LOCK_ENABLED = env("LOCK_ENABLED", "0") == "1"

# "Reserve now, pay at the venue": the slot is held this long and must be confirmed in that time
# (pay online, or call the arena). Not offered when the slot starts sooner than RESERVE_MIN_LEAD_MIN.
RESERVE_HOLD_HOURS = env_int("RESERVE_HOLD_HOURS", 3)
RESERVE_MIN_LEAD_MIN = env_int("RESERVE_MIN_LEAD_MIN", 60)

# First booking discount for guests who verify their mobile number by OTP.
FIRST_BOOKING_DISCOUNT_PCT = env_int("FIRST_BOOKING_DISCOUNT_PCT", 15)

# Referral: when a member's friend takes their first membership, the member gets this much credit
# (rupees) taken off their next membership payment.
REFERRAL_REWARD = env_int("REFERRAL_REWARD", 300)

# Event / party enquiries: an alert goes to this staff mobile (leave empty to see them in Admin → Events only)
EVENT_NOTIFY_PHONE = env("EVENT_NOTIFY_PHONE", "")
EVENT_NOTIFY_CHANNEL = env("EVENT_NOTIFY_CHANNEL", "whatsapp")

# Shown on the landing page, reservations and messages.
ARENA_PHONE = env("ARENA_PHONE", "+91 99266 86970")
ARENA_ADDRESS = env("ARENA_ADDRESS", "68/8, Tejpur Gadbadi, Devendra Nagar Service Lane, Near MPEB Annapurna Zone Office, Chanakyapuri Square, Annapurna Road, Indore, Madhya Pradesh")
# Google Maps: a search for the address, unless a share link from Google Maps is set
ARENA_MAPS_URL = env("ARENA_MAPS_URL") or ("https://www.google.com/maps/search/?api=1&query="
                                           + __import__("urllib.parse").parse.quote_plus("NetRush, " + ARENA_ADDRESS))
# WhatsApp chat link for the arena's number (wa.me wants the digits only, with the country code)
# The website's WhatsApp buttons open a chat with this first message already typed, so visitors never need to call
ARENA_WHATSAPP_TEXT = env("ARENA_WHATSAPP_TEXT", "Hi NetRush! I have a query.")
ARENA_WHATSAPP = (env("ARENA_WHATSAPP") or ("https://wa.me/" + "".join(ch for ch in ARENA_PHONE if ch.isdigit()))) \
    + "?text=" + __import__("urllib.parse").parse.quote(ARENA_WHATSAPP_TEXT)
ARENA_INSTAGRAM = env("ARENA_INSTAGRAM", "")

# Door code: works from this many minutes before the slot until the slot ends.
DOOR_CODE_LEAD_MIN = env_int("DOOR_CODE_LEAD_MIN", 10)
# 0 = the guest's door code is sent once, DOOR_CODE_LEAD_MIN before the slot (one message per booking).
# 1 = also send it with the booking confirmation (it still only opens the door inside its window).
DOOR_CODE_AT_BOOKING = env("DOOR_CODE_AT_BOOKING", "0") == "1"
# Face-recognition entry is for members (monthly / club membership). 1 = academy players with paid
# fees get it too.
ACADEMY_DOOR_ACCESS = env("ACADEMY_DOOR_ACCESS", "0") == "1"
DOOR_CODE_GRACE_MIN = env_int("DOOR_CODE_GRACE_MIN", 0)  # extra minutes after slot end
DOOR_CODE_DIGITS = env_int("DOOR_CODE_DIGITS", 6)

# Membership / academy-fee reminders: days-before-expiry that trigger a message.
REMINDER_DAYS = [int(x) for x in env("REMINDER_DAYS", "3,0").split(",")]   # 3 days before + the last day
REMINDER_HOUR = env_int("REMINDER_HOUR", 10)  # local hour the daily reminder run happens

# Providers
# SMS is frozen: every code and message goes by WhatsApp. SMS in India needs DLT registration; to bring it
# back later, register on DLT, fill in the MSG91 settings and set SMS_ENABLED=1 (see the appendix of DEPLOY.md).
# Staff (admin, reception) log in with phone + password + a code sent to that phone on WhatsApp, so a leaked
# password alone can't be used to hand out memberships. Skipped automatically while WhatsApp isn't connected.
STAFF_LOGIN_CODE = env("STAFF_LOGIN_CODE", "1") == "1"
STAFF_SESSION_HOURS = env_int("STAFF_SESSION_HOURS", 16)   # one shift; then log in again
SMS_ENABLED = env("SMS_ENABLED", "0") == "1"
SMS_PROVIDER = env("SMS_PROVIDER", "console")            # console | twilio | msg91 | 2factor (OTP only)
TWOFACTOR_API_KEY = env("TWOFACTOR_API_KEY")
TWOFACTOR_TEMPLATE = env("TWOFACTOR_TEMPLATE", "OTP1")
WHATSAPP_PROVIDER = env("WHATSAPP_PROVIDER", "console")  # console | meta
LOCK_PROVIDER = env("LOCK_PROVIDER", "console")          # zkteco | console | http_bridge | ttlock
PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", "none")       # none | razorpay

TWILIO_SID = env("TWILIO_SID")
TWILIO_TOKEN = env("TWILIO_TOKEN")
TWILIO_FROM = env("TWILIO_FROM")

MSG91_AUTHKEY = env("MSG91_AUTHKEY")
MSG91_SENDER = env("MSG91_SENDER")
# India DLT: every SMS must match a registered template. One MSG91 flow id per message kind.
MSG91_FLOWS = {
    "door_code": env("MSG91_FLOW_DOOR_CODE"),
    "booking_confirmed": env("MSG91_FLOW_BOOKING"),
    "membership_reminder": env("MSG91_FLOW_MEMBERSHIP"),
    "academy_fee_reminder": env("MSG91_FLOW_ACADEMY"),
    "login_otp": env("MSG91_FLOW_LOGIN"),
    "booking_cancelled": env("MSG91_FLOW_CANCELLED"),
    "refund_issued": env("MSG91_FLOW_REFUND"),
    "membership_confirmed": env("MSG91_FLOW_MEMBERSHIP_OK"),
    "reservation_received": env("MSG91_FLOW_RESERVED"),
    "reservation_released": env("MSG91_FLOW_RELEASED"),
    "referral_reward": env("MSG91_FLOW_REFERRAL"),
    "event_enquiry": env("MSG91_FLOW_EVENT"),
}

WA_TOKEN = env("WA_TOKEN")
WA_PHONE_NUMBER_ID = env("WA_PHONE_NUMBER_ID")
WA_API_VERSION = env("WA_API_VERSION", "v23.0")  # Meta retires each version about 2 years after release
WA_LANG = env("WA_LANG", "en")
# Business-initiated WhatsApp messages must use Meta-approved templates.
WA_TEMPLATES = {
    "door_code": env("WA_TPL_DOOR_CODE", "door_code"),
    "booking_confirmed": env("WA_TPL_BOOKING", "booking_confirmed"),
    "membership_reminder": env("WA_TPL_MEMBERSHIP", "membership_reminder"),
    "academy_fee_reminder": env("WA_TPL_ACADEMY", "academy_fee_reminder"),
    "login_otp": env("WA_TPL_LOGIN", "login_otp"),
    "booking_cancelled": env("WA_TPL_CANCELLED", "booking_cancelled"),
    "refund_issued": env("WA_TPL_REFUND", "refund_issued"),
    "membership_confirmed": env("WA_TPL_MEMBERSHIP_OK", "membership_confirmed"),
}

# ZKTeco MiniAC Plus terminal on the arena's network (Menu → Comm. → Ethernet shows its IP).
ZK_IP = env("ZK_IP", "192.168.1.201")
ZK_PORT = env_int("ZK_PORT", 4370)
ZK_COMM_KEY = env_int("ZK_COMM_KEY", 0)        # Menu → Comm. → PC Connection → Comm Key (0 = none)
# Access groups set up once on the terminal (Menu → Access Control): members with paid-up plans and
# door codes go in the first; lapsed members in the second, whose time zone never allows entry.
ZK_ACTIVE_GROUP = env("ZK_ACTIVE_GROUP", "1")
ZK_BLOCKED_GROUP = env("ZK_BLOCKED_GROUP", "2")
ZK_LOG_EVERY_MIN = env_int("ZK_LOG_EVERY_MIN", 2)   # how often the entry log is read
ZK_LOG_DAYS = env_int("ZK_LOG_DAYS", 3)        # only log records this recent are imported
ZK_CLEAR_LOGS = env("ZK_CLEAR_LOGS", "0") == "1"    # empty the terminal's log after importing it
# What the door-code message tells people to do at the keypad. Confirm the exact steps on your terminal.
DOOR_KEYPAD_STEPS = env("DOOR_KEYPAD_STEPS",
                        "At the door keypad type the code, press OK, then type it again and press OK.")

LOCK_BRIDGE_URL = env("LOCK_BRIDGE_URL")        # http_bridge: your on-site bridge service
LOCK_BRIDGE_SECRET = env("LOCK_BRIDGE_SECRET")
TTLOCK_API = env("TTLOCK_API", "https://euapi.ttlock.com")
TTLOCK_CLIENT_ID = env("TTLOCK_CLIENT_ID")
TTLOCK_ACCESS_TOKEN = env("TTLOCK_ACCESS_TOKEN")
TTLOCK_LOCK_ID = env("TTLOCK_LOCK_ID")

# Shared secret the door device uses to sign /api/lock/* calls (see access.py).
DEVICE_SECRET = env("DEVICE_SECRET", "change-me-device-secret")
# How the door controller proves itself on /api/lock/*:
#   hmac — signed requests (X-Timestamp / X-Signature), for controllers we program ourselves
#   ip   — the controller's LAN address is on LOCK_ALLOWED_IPS (most bought controllers can't sign)
# Either way the lock API only answers requests made directly on the local network, never ones that
# came in through the internet (Netlify / Cloudflare Tunnel).
LOCK_AUTH = env("LOCK_AUTH", "hmac")
LOCK_ALLOWED_IPS = [x.strip() for x in env("LOCK_ALLOWED_IPS", "").split(",") if x.strip()]

RAZORPAY_KEY_ID = env("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = env("RAZORPAY_KEY_SECRET")
RAZORPAY_WEBHOOK_SECRET = env("RAZORPAY_WEBHOOK_SECRET")  # catches payments whose browser closed early

# Customers can pay online only once Razorpay is connected. Until then "Pay now" is hidden and the
# site offers "reserve, pay at venue"; the desk takes cash, UPI and card.
ONLINE_PAY = PAYMENT_PROVIDER == "razorpay" and bool(RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET)
RAZORPAY_TEST_KEYS = PAYMENT_PROVIDER == "razorpay" and RAZORPAY_KEY_ID.startswith("rzp_test_")

# Behind a hosting proxy (Render, Railway, nginx…) the client's IP is the last X-Forwarded-For entry.
TRUST_PROXY = env("TRUST_PROXY", "0") == "1"
# Behind Netlify + Cloudflare Tunnel the real visitor address arrives in a named header instead
# (e.g. X-Nf-Client-Connection-Ip). Only used for rate limiting.
CLIENT_IP_HEADER = env("CLIENT_IP_HEADER", "")

# Firebase Phone Auth: sends SMS login / verification codes (Firebase console → Project settings).
FIREBASE_PROJECT_ID = env("FIREBASE_PROJECT_ID")
FIREBASE_API_KEY = env("FIREBASE_API_KEY")
FIREBASE_AUTH_DOMAIN = env("FIREBASE_AUTH_DOMAIN", f"{FIREBASE_PROJECT_ID}.firebaseapp.com" if FIREBASE_PROJECT_ID else "")
FIREBASE_APP_ID = env("FIREBASE_APP_ID")

# Each customer picks ONE channel (WhatsApp or SMS) for codes and messages. Used when they haven't.
DEFAULT_CHANNEL = env("DEFAULT_CHANNEL", "whatsapp")

# Daily copy of the database (keep this folder on another drive or a synced Google Drive / OneDrive folder).
BACKUP_DIR = env("BACKUP_DIR", str(ROOT / "data" / "backups"))
BACKUP_KEEP_DAYS = env_int("BACKUP_KEEP_DAYS", 30)

ADMIN_PHONE = env("ADMIN_PHONE", "9999999999")
ADMIN_PASSWORD = env("ADMIN_PASSWORD", "admin123")
# First receptionist login (created on first run; the admin can add more in the panel).
RECEPTION_PHONE = env("RECEPTION_PHONE", "8888888888")
RECEPTION_PASSWORD = env("RECEPTION_PASSWORD", "desk123")

# Courts are seeded once; edit here before first run (or in the DB afterwards).
COURTS = [
    ("B1", "badminton", "Badminton Court 1"),
    ("B2", "badminton", "Badminton Court 2"),
    ("P1", "padel", "Padel Court"),
    ("K1", "pickleball", "Pickleball Court 1"),
    ("K2", "pickleball", "Pickleball Court 2"),
]
# Price per court per hour, in rupees (a slot of SLOT_MIN minutes is charged pro rata).
PRICES_PER_HOUR = {
    "badminton": env_int("PRICE_BADMINTON", 900),
    "padel": env_int("PRICE_PADEL", 1800),
    "pickleball": env_int("PRICE_PICKLEBALL", 500),
}
PRICES = {sport: p * SLOT_MIN // 60 for sport, p in PRICES_PER_HOUR.items()}
PLAYERS_PER_COURT = env_int("PLAYERS_PER_COURT", 6)   # the price is per court; up to this many play on it

# Sport memberships (monthly, sold at the desk, renewable online). Kept in step with the plans table on start.
SPORT_PLANS = [
    ("Badminton Membership", "badminton", env_int("PLAN_BADMINTON_MONTHLY", 2000)),
    ("Pickleball Membership", "pickleball", env_int("PLAN_PICKLEBALL_MONTHLY", 2500)),
    ("Padel Membership", "padel", env_int("PLAN_PADEL_MONTHLY", 6000)),
]
MEMBERSHIP_MONTH_OPTIONS = [int(x) for x in env("MEMBERSHIP_MONTHS", "1,3,6").split(",")]
# Paid trial at the venue: 0 = fee not announced yet ("ask at the reception")
TRIAL_FEE = env_int("TRIAL_FEE", 0)
# Asked about by phone or the enquiry form, never booked online
ENQUIRY_ONLY = [x.strip() for x in env("ENQUIRY_ONLY", "NetRush Club,Membership & paid trial,Yoga classes,Arena hire,Events & parties,Academy").split(",") if x.strip()]

# Invoices (membership, club, academy): the seller's details printed on each
INVOICE_NAME = env("INVOICE_NAME", FACILITY_NAME)
INVOICE_GSTIN = env("INVOICE_GSTIN")          # leave empty if not GST-registered
INVOICE_PREFIX = env("INVOICE_PREFIX", "NR")

# Membership bought online in the member portal: all courts, fingerprint entry.
ONLINE_MEMBERSHIP_MONTHLY = env_int("ONLINE_MEMBERSHIP_MONTHLY", 2000)
ONLINE_MEMBERSHIP_MONTH_OPTIONS = [int(x) for x in env("ONLINE_MEMBERSHIP_MONTHS", "1,3,6").split(",")]

# Club membership: every sport, a fixed number of court hours per club month, each hour its own 6-digit
# serial number (see app/club.py). Sold and renewed at the desk; renewable online once a price is set.
CLUB_HOURS = {
    "badminton": env_int("CLUB_HOURS_BADMINTON", 26),
    "pickleball": env_int("CLUB_HOURS_PICKLEBALL", 20),
    "padel": env_int("CLUB_HOURS_PADEL", 7),
}
# Club prices for each length: months:price. 1:6000,3:16000,6:30000,12:50000
CLUB_PRICES = {int(m): int(p) for m, p in (x.split(":") for x in
               env("CLUB_PRICES", "1:6000,3:16000,6:30000,12:50000").split(",") if ":" in x)}
CLUB_PRICE_MONTHLY = CLUB_PRICES.get(1, 0)
CLUB_MONTH_OPTIONS = sorted(CLUB_PRICES) or [1, 3, 6, 12]
CLUB_RETURN_HOURS = env_int("CLUB_RETURN_HOURS", 6)         # cancel this far ahead and the hours come back
# Face entry for club members too? Off: they enter with their booking's serial, which is what keeps each
# sport's hours honest. Turn on only if the club wants walk-in access on top.
CLUB_FACE_ACCESS = env("CLUB_FACE_ACCESS", "0") == "1"

# Customer cancellation refunds: full refund if cancelled this many hours ahead, partial
# (REFUND_PARTIAL_PCT) if at least REFUND_PARTIAL_HOURS ahead, nothing after that.
# Cancelling is allowed until the slot starts. A cancellation by staff always refunds in full.
REFUND_FULL_HOURS = env_int("REFUND_FULL_HOURS", 24)
REFUND_PARTIAL_HOURS = env_int("REFUND_PARTIAL_HOURS", 6)
REFUND_PARTIAL_PCT = env_int("REFUND_PARTIAL_PCT", 50)
