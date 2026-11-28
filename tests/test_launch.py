"""Launch-day features: desk onboarding over WhatsApp, invoices and part payments, importing existing members,
club price tiers, 3-day / last-day reminders, staff login codes, the rate card."""
from datetime import timedelta

from tests.test_core import T0, Base  # first: it sets the test environment

from app import auth, club, clock, config, db, events, invoices, members  # noqa: E402


class LaunchTests(Base):
    def setUp(self):
        super().setUp()
        self.uid = self.run_quiet(members.upsert_person, "Meera Iyer", "9822233344")
        self.badminton = db.one("SELECT id FROM plans WHERE name='Badminton Membership'")["id"]

    def body(self, kind):
        rows = self.sent(kind)
        return rows[-1]["body"] if rows else ""

    def test_new_member_gets_login_and_invoice_on_whatsapp(self):
        m = self.run_quiet(members.add_membership, self.uid, self.badminton, 1, "Asha", "upi")
        self.assertEqual((m["paid"], m["balance"]), (2000, 0))
        pw = m["temp_password"]
        self.assertEqual(len(pw), 8)
        msg = self.body("member_welcome")
        for part in ("NR-", pw, "/portal", "/invoice?n=", "Badminton Membership"):
            self.assertIn(part, msg)
        token, must_change = auth.member_login(auth.member_id(self.uid), pw)   # the WhatsApp password works
        self.assertTrue(must_change)                                          # and must be replaced first
        m2 = self.run_quiet(members.add_membership, self.uid, self.badminton, 3, "Asha", "cash")
        self.assertIsNone(m2["temp_password"])                                # renewal: no new password
        self.assertIn("renewed until", self.body("membership_renewed"))

    def test_part_payment_then_collect_the_balance(self):
        m = self.run_quiet(members.add_membership, self.uid, self.badminton, 3, "Asha", "cash", 2500)
        self.assertEqual((m["paid"], m["balance"]), (2500, 3500))
        inv = invoices.for_ref("membership", m["id"])
        self.assertEqual((inv["amount"], inv["status"]), (6000, "part-paid"))
        with self.assertRaises(members.MemberError):
            self.run_quiet(members.collect, "membership", m["id"], 4000, "Asha")   # more than owed
        inv = self.run_quiet(members.collect, "membership", m["id"], 3500, "Ravi", "upi")
        self.assertEqual((inv["balance"], inv["status"]), (0, "paid"))
        self.assertIn("Balance due: Rs 0", self.body("payment_received"))
        pub = invoices.public(inv)
        self.assertEqual([p["amount"] for p in pub["payments"]], [2500, 3500])
        self.assertIsNone(invoices.by_link(inv["number"], "wrong-secret"))
        self.assertEqual(invoices.by_link(inv["number"], inv["secret"])["id"], inv["id"])

    def test_import_existing_member_keeps_their_renewal_date(self):
        until = (clock.today() + timedelta(days=17)).isoformat()
        m = self.run_quiet(members.import_member, self.uid, self.badminton, until, "Asha")
        self.assertEqual((m["start_date"], m["end_date"], m["price"]), (clock.today().isoformat(), until, 0))
        self.assertTrue(m["temp_password"])
        self.assertIn("active until", self.body("member_welcome"))
        self.assertEqual(db.all_("SELECT * FROM payments WHERE user_id=?", self.uid), [])   # nothing charged
        with self.assertRaises(members.MemberError):
            members.import_member(self.uid, self.badminton, "2020-01-01")

    def test_import_existing_club_member(self):
        until = (clock.today() + timedelta(days=12)).isoformat()                # current club month ends then
        m = self.run_quiet(club.import_existing, self.uid, until, 3, "Asha")
        u = club.usage(self.uid)
        self.assertEqual(u["current"]["to"], until)
        self.assertEqual(len(u["months"]), 3)
        self.assertTrue(m["temp_password"])

    def test_club_prices_by_length_and_part_payment(self):
        self.assertEqual([club.price_for(n) for n in (1, 3, 6, 12)], [6000, 16000, 30000, 50000])
        m = self.run_quiet(club.sell, self.uid, 3, "Asha", "cash", 10000)
        self.assertEqual((m["price"], m["balance"]), (16000, 6000))
        self.run_quiet(members.collect, "club", m["id"], 6000, "Asha", "card")
        self.assertEqual(invoices.for_ref("club", m["id"])["status"], "paid")

    def test_reminders_three_days_before_and_on_the_last_day(self):
        saved = config.REMINDER_DAYS
        config.REMINDER_DAYS = [3, 0]
        try:
            m = self.run_quiet(members.add_membership, self.uid, self.badminton, 1, "Asha")
            end = clock.parse(m["end_date"] + " 08:00")
            clock.set_now(end - timedelta(days=4))
            self.run_quiet(members.send_reminders)
            self.assertNotIn("9822233344", [r["to_phone"] for r in self.sent("membership_reminder")])
            clock.set_now(end - timedelta(days=3))
            self.run_quiet(members.send_reminders)
            self.assertIn("ends in 3 days", self.body("membership_reminder"))
            clock.set_now(end)
            self.run_quiet(members.send_reminders)
            self.assertIn("last day", self.body("membership_last_day"))
        finally:
            config.REMINDER_DAYS = saved

    def test_staff_login_needs_the_whatsapp_code(self):
        phone, pw = config.RECEPTION_PHONE, config.RECEPTION_PASSWORD
        self.assertIsNone(self.run_quiet(auth.staff_login, phone, pw))       # code sent, no session yet
        sent = [r for r in self.sent("login_otp") if r["to_phone"] == phone]
        self.assertEqual(len(sent), 1)
        with self.assertRaises(auth.AuthError):
            auth.staff_login(phone, pw, "000000")
        code = db.one("SELECT code_hash FROM login_otps WHERE phone=?", phone)
        self.assertIsNotNone(code)
        with self.assertRaises(auth.AuthError):
            auth.staff_login(phone, "wrong-password", "123456")               # the code alone is not enough
        saved = config.WHATSAPP_PROVIDER
        config.WHATSAPP_PROVIDER = "console"                                  # WhatsApp not connected yet
        try:
            token = auth.staff_login(phone, pw)
            self.assertEqual(auth.user_for(token)["role"], "reception")
        finally:
            config.WHATSAPP_PROVIDER = saved

    def test_staff_login_with_the_right_code(self):
        phone, pw = config.ADMIN_PHONE, config.ADMIN_PASSWORD
        real = auth.secrets.randbelow
        auth.secrets.randbelow = lambda n: 424242
        try:
            self.run_quiet(auth.staff_login, phone, pw)
        finally:
            auth.secrets.randbelow = real
        token = auth.staff_login(phone, pw, "424242")
        self.assertEqual(auth.user_for(token)["role"], "admin")
        expires = clock.parse(db.one("SELECT expires_at FROM sessions WHERE token=?", token)["expires_at"])
        self.assertEqual(expires - clock.now(), timedelta(hours=config.STAFF_SESSION_HOURS))   # one shift

    def test_rate_card(self):
        import server
        p = server.pricing(None)
        self.assertEqual({c["sport"]: c["per_hour"] for c in p["courts"]}, {"badminton": 900, "padel": 1800, "pickleball": 500})
        self.assertEqual(p["players_per_court"], 6)
        names = {pl["name"]: pl["price"] for pl in p["plans"]}
        self.assertEqual({k: names[k] for k in ("Badminton Membership", "Pickleball Membership", "Padel Membership")},
                         {"Badminton Membership": 2000, "Pickleball Membership": 2500, "Padel Membership": 6000})
        self.assertEqual([x["price"] for x in p["club"]["prices"]], [6000, 16000, 30000, 50000])
        self.assertIn("Yoga classes", p["enquiry_only"])

    def test_enquiry_topics(self):
        eid = self.run_quiet(events.submit, "Kiran Shah", "9811100099", 1, "Morning batch?", None, None, None,
                             "Yoga classes")
        self.assertEqual(db.one("SELECT topic FROM event_enquiries WHERE id=?", eid)["topic"], "Yoga classes")
        eid = self.run_quiet(events.submit, "Kiran Shah", "9811100098", 30, None, None, None, None, "anything else")
        self.assertEqual(db.one("SELECT topic FROM event_enquiries WHERE id=?", eid)["topic"], "Events & parties")

    def test_academy_part_payment(self):
        bid = db.one("SELECT id FROM academy_batches LIMIT 1")["id"]
        e = self.run_quiet(members.enroll, self.uid, bid, "Beginner", 1, "Asha", "cash", 1000)
        self.assertEqual(e["balance"], 2000)
        self.assertTrue(e["temp_password"])
