"""The live setup: SMS frozen, every code and message on WhatsApp."""
from datetime import datetime

from tests.test_core import Base  # first: it sets the test environment

from app import access, auth, bookings, clock, config, db, firebase, health, notify  # noqa: E402


class WhatsAppOnlyTests(Base):
    def setUp(self):
        super().setUp()
        self.saved = (config.SMS_ENABLED, config.FIREBASE_PROJECT_ID, config.FIREBASE_API_KEY)
        config.SMS_ENABLED = False

    def tearDown(self):
        config.SMS_ENABLED, config.FIREBASE_PROJECT_ID, config.FIREBASE_API_KEY = self.saved
        super().tearDown()

    def channels(self, kind):
        return [r["channel"] for r in db.all_("SELECT channel FROM notifications WHERE kind=?", kind)]

    def test_only_whatsapp_is_offered(self):
        self.assertEqual(notify.message_channels(), ["whatsapp"])
        self.assertEqual(auth.otp_channels(), ["whatsapp"])

    def test_someone_who_chose_sms_still_gets_whatsapp(self):
        db.conn().execute("UPDATE users SET pref_channel='sms' WHERE phone='9000000001'")
        self.assertEqual(notify.channels_for("9000000001", "membership_reminder"), ["whatsapp"])
        b = self.run_quiet(bookings.create, "P1", "2026-09-28", "20:00", 1, "Riya", "9811111111", None,
                           "reserve", None, None, None, "sms")["booking"]
        self.assertEqual(self.channels("reservation_received"), ["whatsapp"])
        self.run_quiet(bookings.confirm_reservation, b["id"], "Asha")
        clock.set_now(datetime(2026, 9, 28, 19, 50))
        self.run_quiet(access.issue_due_codes)
        self.assertEqual(self.channels("door_code"), ["whatsapp"])

    def test_login_codes_go_by_whatsapp_and_firebase_is_off(self):
        config.FIREBASE_PROJECT_ID, config.FIREBASE_API_KEY = "proj", "key"
        self.assertFalse(firebase.enabled())                     # Firebase sends SMS: frozen with it
        self.run_quiet(auth.request_login_code, "9812345678", None, "sms")
        self.assertEqual(self.channels("login_otp"), ["whatsapp"])

    def test_health_page(self):
        rows = {c["area"]: c for c in health.checks()}
        self.assertEqual(rows["SMS"]["status"], "ok")
        self.assertIn("WhatsApp", rows["SMS"]["summary"])
        self.assertEqual(rows["Customer messages"]["status"], "ok")
        saved = config.WHATSAPP_PROVIDER
        config.WHATSAPP_PROVIDER = "console"
        try:
            rows = {c["area"]: c for c in health.checks()}
            self.assertEqual(rows["Customer messages"]["status"], "bad")
            with self.assertRaises(auth.AuthError):               # no way to send a code at all
                self.run_quiet(auth.request_login_code, "9812345678")
        finally:
            config.WHATSAPP_PROVIDER = saved

    def test_config_tells_the_pages(self):
        import server
        cfg = server.get_config(None)
        self.assertFalse(cfg["sms"])
        self.assertEqual(cfg["default_channel"], "whatsapp")
        self.assertEqual(cfg["message_channels"], ["whatsapp"])
        self.assertIsNone(cfg["firebase"])
