# NetRush go-live walkthrough

The order to do things in, every account and ID you need, and exactly where each one goes. The detailed
click-by-click steps for each part are in [DEPLOY.md](DEPLOY.md); this page is the map.

Every ID or key goes into **one file**, `C:\netrush\.env`, on the arena laptop. After changing it, double-click
`C:\netrush\deploy\windows\restart.cmd`. Never send `.env` to anyone or put it on GitHub (it's git-ignored).

## Start these first: they take days to approve

| What | Where | Typical wait | Needed for |
|---|---|---|---|
| Meta Business verification + WhatsApp templates | business.facebook.com, developers.facebook.com | 1–5 days | **Every** code and message (SMS is switched off) |
| Razorpay account KYC | dashboard.razorpay.com | 2–5 days | "Pay now" and online renewals |
| Domain `netrush.in` moved to Cloudflare | Cloudflare + your domain seller | a few hours | The website address |

Keep your **GST certificate, PAN, cancelled cheque / bank details and business address proof** ready: all four
ask for some of them. Until messages or Razorpay are approved the site still works: customers reserve and pay at
the venue, and the desk reads door codes from Admin → Today.

## Every ID, where you get it, where it goes

| Setting in `.env` | What it is | Where you get it |
|---|---|---|
| `ADMIN_PHONE`, `ADMIN_PASSWORD` | Your admin login | You choose (not `admin123`, which is refused) |
| `RECEPTION_PHONE`, `RECEPTION_PASSWORD` | The front-desk login | You choose (not `desk123`) |
| `ARENA_PHONE`, `ARENA_ADDRESS`, `ARENA_MAPS_URL`, `ARENA_INSTAGRAM` | Shown on the site and in messages | Yours; Maps link from Google Maps → Share |
| `EVENT_NOTIFY_PHONE` | Staff mobile that gets event enquiries | Yours |
| `ZK_IP` | The door terminal's address, e.g. `192.168.1.201` | Terminal: Menu → Comm. → Ethernet (fix it in the router) |
| `ZK_COMM_KEY` | The terminal's connection password (`0` = none) | Terminal: Menu → Comm. → PC Connection |
| `DOOR_KEYPAD_STEPS` | What a guest types at the keypad | Confirm with the installer on the real terminal |
| `BACKUP_DIR` | Folder for the daily backup | A Google Drive / OneDrive folder synced on the laptop, e.g. `C:\Users\<you>\Google Drive\NetRush backups` |
| `WA_TOKEN` | Permanent WhatsApp access token | Meta Business settings → System users → Generate token (WhatsApp permissions) |
| `WA_PHONE_NUMBER_ID` | Your WhatsApp sender number's ID (not the phone number) | developers.facebook.com → your app → WhatsApp → API setup |
| (template names) | `door_code`, `booking_confirmed`, `login_otp`, … | Create them in WhatsApp Manager: see "WhatsApp templates to create" below |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | Live API keys (`rzp_live_…`) | Razorpay → Account & Settings → API keys |
| `RAZORPAY_WEBHOOK_SECRET` | A secret you invent for the webhook | Razorpay → Webhooks → add `https://netrush.in/api/payments/razorpay-webhook`, event `payment.captured` |
| `CLUB_PRICES` | Club prices by length | Already `1:6000,3:16000,6:30000,12:50000`; change only if the prices change |
| `TRIAL_FEE` | Paid trial fee | Leave `0` ("ask at the reception") until it's decided |

And switch these on once the matching IDs are in:

| Setting | Set to | When |
|---|---|---|
| `WHATSAPP_PROVIDER` | `meta` | WhatsApp token, number ID and templates are approved |
| `PAYMENT_PROVIDER` | `razorpay` | Live Razorpay keys are in |

Two more accounts with no ID in `.env`:

- **Cloudflare** (free): owns the `netrush.in` DNS and runs the tunnel `api.netrush.in → laptop`. The tunnel
  token is installed once on the laptop as a Windows service (DEPLOY.md steps 3–4).
- **Netlify** (free): serves the pages from the GitHub repo `khaasaadmi/netrush` (DEPLOY.md step 5).

## Day 1: the spare laptop becomes the server

1. **Laptop:** Windows 10/11, plugged in, on a UPS if possible, cable to the arena router. Log in to Windows once.
2. **Router:** reserve fixed addresses for the laptop and the ZKTeco terminal (DHCP reservation).
3. Copy `deploy\windows\install.ps1` from GitHub onto the laptop (or a USB stick).
4. Start → type PowerShell → right-click → **Run as administrator**, then:
   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```
   It installs Python, Git and cloudflared, downloads NetRush to `C:\netrush`, and opens `.env` in Notepad.
   Fill in the staff logins, arena details, `ZK_IP`, `ZK_COMM_KEY` and `BACKUP_DIR`; save; close Notepad.
   It then sets NetRush to start at boot, switches off sleep (including with the lid closed) and prints
   **"NetRush is running"**.
5. On the laptop open `http://localhost:8000/admin`, log in, open **Team & health**. Red rows tell you what's left.

From then on: change settings → `restart.cmd`; new version from GitHub → `update.cmd`.

## Day 1–2: put it on the internet

6. **Cloudflare:** add `netrush.in`, change the nameservers at your domain seller, create the tunnel `netrush`,
   run its install command on the laptop, add public hostname `api.netrush.in → http://localhost:8000`.
   Check `https://api.netrush.in/healthz` shows `{"ok": true}`.
7. **Netlify:** import `khaasaadmi/netrush` (no build settings needed), add the domain `netrush.in`, add the DNS
   records it shows in Cloudflare with the orange cloud **off**. Check `https://netrush.in/healthz`.

## Day 2: the door terminal (with the installer)

8. On the terminal: access group **1** = opening hours, group **2** = no access (DEPLOY.md step 7).
9. Ask the installer what a guest types for a code (user ID + password): write it into `DOOR_KEYPAD_STEPS`.
10. Enrol a staff face as a test, put its user ID in Admin → People → Edit → "User ID on the door terminal".
11. Team & health → "Door terminal (ZKTeco)" should be green.

## As approvals arrive

12. **WhatsApp approved:** paste token and number ID, `WHATSAPP_PROVIDER=meta`, `restart.cmd`.
13. **Razorpay live:** paste keys and webhook secret, `PAYMENT_PROVIDER=razorpay`, `restart.cmd`.

## WhatsApp templates to create

Everything (login codes, booking messages, door codes, reminders) goes by WhatsApp, so create these in
**WhatsApp Manager → Message templates**, language **English**. The name must match exactly. The `{{1}}, {{2}}…`
must be in this order: the server fills them in that order. Meta rejects a template that starts or ends with a
`{{n}}`, so keep the wording below (you can change the words around the numbers).

| Name | Category | Text |
|---|---|---|
| `login_otp` | **Authentication** | Meta's fixed text ("{{1}} is your verification code"), with a **Copy code** button |
| `door_code` | Utility | `Hi {{1}}, your NetRush entry code for {{3}} is {{2}}. It works from {{4}} to {{5}}. At the door keypad type the code, press OK, then type it again and press OK. Enjoy your game!` |
| `booking_confirmed` | Utility | `Hi {{1}}, booking {{2}} is confirmed: {{3}}, {{4}}. Your door entry code will be sent {{5}} minutes before your slot. See you at NetRush!` |
| `reservation_received` | Utility | `Hi {{1}}, we are holding {{3}}, {{4}} for you (ref {{2}}, {{7}}). Confirm by {{5}}: pay online from your booking link or call {{6}}. After that the slot is released.` |
| `reservation_released` | Utility | `Hi {{1}}, your reservation {{2}} ({{3}}, {{4}}) was not confirmed in time and has been released. Book again any time at netrush.in/book` |
| `booking_cancelled` | Utility | `Hi {{1}}, booking {{2}} ({{3}}, {{4}}) is cancelled. {{5}} Thank you, NetRush.` |
| `refund_issued` | Utility | `Hello, {{1}} has been refunded for {{2}}. It reaches your account in {{3}}. NetRush` |
| `member_welcome` | Utility | `Welcome to NetRush, {{1}}! Your {{4}} is active until {{5}}. Your login: Member ID {{2}}, temporary password {{3}}. Log in at {{6}} and choose your own password. Your invoice: {{7}} See you on court!` |
| `membership_renewed` | Utility | `Hi {{1}}, thank you for renewing! Your {{2}} is now active until {{3}}. Your invoice: {{4}} See you on court!` |
| `membership_reminder` (3 days before) | Utility | `Hi {{1}}, a quick reminder: your {{2}} {{4}} ({{3}}). Renew at the reception or at netrush.in/portal to keep playing without a break.` |
| `membership_last_day` | Utility | `Hi {{1}}, today is the last day of your {{2}}. Renew today at the reception or at {{3}} so you don't miss a game.` |
| `payment_received` | Utility | `Hi {{1}}, we received {{2}} for {{3}}. Balance due: {{4}}. Your invoice: {{5}} Thank you!` |
| `academy_fee_reminder` | Utility | `Hi {{1}}, academy fees for {{2}} are paid until {{3}} and {{4}}. Please renew to continue training.` |
| `referral_reward` | Utility | `Hi {{1}}, {{2}} just joined NetRush with your referral. {{3}} credit added: you now have {{4}} off your next membership payment. Thank you!` |
| `event_enquiry` (to staff) | Utility | `New event enquiry from {{1}} ({{2}}) for {{3}} people. Message: {{4}}. Details in Admin > Events.` |

- The door-code sentence about the keypad must be what guests really type on your terminal: confirm it with the
  installer before submitting, and put the same sentence in `DOOR_KEYPAD_STEPS`.
- **Before Monday, submit these first:** `login_otp` (also used for staff login codes), `member_welcome`,
  `membership_renewed`, `door_code`, `booking_confirmed`, `reservation_received`. Approval usually takes minutes
  to a few hours. The reminders (`membership_reminder`, `membership_last_day`) are needed from the first renewal.
- `member_welcome` carries the temporary password. If Meta rejects it for that, tell me: I'll switch it to a
  one-time "set your password" link instead.
- `staff_login_code` doesn't need its own template: staff codes use `login_otp`.
- Meta adds the sample values it asks for; use realistic ones (e.g. `Riya`, `482913`, `Badminton Court 1`).

## SMS is switched off

Every login code, booking message and door code goes by **WhatsApp only** (`SMS_ENABLED=0`, the default). The site
asks for a WhatsApp number and never offers SMS. Customers verify their number with a code sent on WhatsApp.
Firebase is off too: its phone login works by SMS and is billed per SMS beyond a small daily test allowance.

To bring SMS back later: register on DLT and set up MSG91 (DEPLOY.md, appendix), fill in the `MSG91_*` settings,
set `SMS_ENABLED=1` and `SMS_PROVIDER=msg91`, and run `restart.cmd`. Customers can then choose WhatsApp or SMS.

## Before opening the doors

Run the launch-day checklist at the end of [DEPLOY.md](DEPLOY.md): a real booking with messages on WhatsApp, the door code
opening the door 10 minutes before, a member login, a club booking using up one hour, and the laptop going offline
while the door keeps working for faces.

## Who enters how

| Person | How they get in | What the server does |
|---|---|---|
| Guest (paid or confirmed booking) | 6-digit code, sent 10 min before the slot | Adds the code to the terminal for the slot, deletes it after |
| Club member | The serial of their booked hour, sent 10 min before | Same as a guest code; each hour uses one serial of that sport |
| Monthly member | Face | Keeps them in group 1 while paid up, group 2 when lapsed; never deletes the face |
| Academy player | With the coach (or face, if `ACADEMY_DOOR_ACCESS=1`) | Same as a monthly member when switched on |

**Face data** stays only on the terminal (see DEPLOY.md step 7): not on the laptop, the backups or any cloud.
