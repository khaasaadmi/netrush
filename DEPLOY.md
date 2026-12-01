# Deploying NetRush

The full setup, in the order to do it. [GO-LIVE.md](GO-LIVE.md) is the one-page map (every ID and where it
goes, the WhatsApp template list); this file has the detailed steps.

```
 customer's phone ──► netrush.in  (Netlify: the pages; stays up even if the arena is offline)
                          │  /api/…  forwarded
                          ▼
                 api.netrush.in  (Cloudflare Tunnel, free; netrush.in's DNS lives at Cloudflare)
                          │  outgoing connection from the laptop: no router ports opened
                          ▼
         NetRush server on the laptop at the arena ◄──► ZKTeco MiniAC Plus (same network)
           • all bookings, members and payments (C:\netrush\data\netrush.db)
           • a backup copy every day (BACKUP_DIR)
           • sends every message through WhatsApp (Meta Cloud API)
```

**How it's set up for launch**

| Part | Choice |
|---|---|
| Server | Spare Windows laptop at the arena (a PC later); all data stays on it |
| Website pages | Netlify (free), from GitHub `khaasaadmi/netrush` |
| Domain `netrush.in` | Bought at GoDaddy, **DNS at Cloudflare** (needed for the tunnel) |
| Messages, login codes, door codes | **WhatsApp only**, sent directly through Meta. SMS is switched off (`SMS_ENABLED=0`) |
| Payments | Razorpay: test keys for your own private tests, then live keys. Desk takes cash / UPI QR / card |
| Door | ZKTeco MiniAC Plus: faces for monthly members, 6-digit codes for guests and club bookings |

- **The door works even if the internet drops:** the laptop talks to the terminal over the arena's own network.
- **If the laptop is off or offline, online booking pauses** (the pages show "briefly unavailable"). Keep it on a
  UPS, plugged in, and wired to the router.
- **Every setting lives in one file:** `C:\netrush\.env`. After changing it, double-click
  `C:\netrush\deploy\windows\restart.cmd`. Never share `.env`.

---

## 1. Network at the arena

1. Connect the laptop and the ZKTeco terminal to the same router, by cable if possible.
2. In the router's settings give both a **fixed address (DHCP reservation)**, e.g. laptop `192.168.1.10`, terminal
   `192.168.1.201`. On the terminal: Menu → Comm. → Ethernet shows its address.
3. On the terminal note the **Comm Key** (Menu → Comm. → PC Connection; `0` means none).

## 2. The server on the laptop

1. Download `deploy/windows/install.ps1` from the GitHub repo onto the laptop (or copy it on a USB stick).
2. Start → type **PowerShell** → right-click → **Run as administrator**, then:
   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```
   It installs Python, Git and cloudflared, downloads NetRush to `C:\netrush` and opens `.env` in Notepad.
3. Fill in at least: `ADMIN_PHONE`, `ADMIN_PASSWORD`, `RECEPTION_PHONE`, `RECEPTION_PASSWORD` (your own; `admin123`
   and `desk123` are refused), `ARENA_PHONE`, `ARENA_ADDRESS`, `ZK_IP`, `ZK_COMM_KEY`, `BACKUP_DIR`. Leave
   `PAYMENT_PROVIDER=none` and `WHATSAPP_PROVIDER=console` for now. Save and close Notepad.
4. The script then makes NetRush start at boot (even before anyone logs in), restart itself if it stops, and never
   sleep (even with the lid closed). It ends with **"NetRush is running"**.
5. On the laptop open <http://localhost:8000/admin>, log in, open **Team & health**. Red rows show what's left.

Day to day: settings changed → `restart.cmd`. New version on GitHub → `update.cmd`. The server's log is
`C:\netrush\data\logs\server.log`.

**Moving to a PC later:** run `install.ps1` on the PC, stop the laptop (Task Scheduler → NetRush → End), copy
`C:\netrush\data\netrush.db` and `.env` to the PC, run `restart.cmd` there, then move the tunnel (step 4) to the PC.

## 3. Domain: GoDaddy → Cloudflare DNS (pages stay on Netlify)

The tunnel only works when Cloudflare manages the domain's DNS, so the nameservers point to Cloudflare, not Netlify.

1. Sign up at <https://dash.cloudflare.com> → **Add a domain** → `netrush.in` → **Free** plan.
2. Cloudflare copies the existing DNS records. Make sure these exist, both with the cloud **grey ("DNS only")**:

   | Type | Name | Content |
   |---|---|---|
   | A | `@` | `75.2.60.5` (Netlify) |
   | CNAME | `www` | `<your-site-name>.netlify.app` |

   Delete any other A / CNAME for `@` or `www`. If netrush.in has email, check its **MX** and **TXT** records came
   across.
3. Cloudflare shows two nameservers. GoDaddy → My Products → netrush.in → **DNS → Nameservers → Change → I'll use
   my own nameservers** → paste Cloudflare's two → Save.
4. Wait for Cloudflare's "netrush.in is active" email (usually 1–3 hours, at most 24).

## 4. Cloudflare Tunnel: api.netrush.in → the laptop

1. Cloudflare → **Zero Trust** (pick any team name, **Free** plan) → **Networks → Tunnels → Create a tunnel →
   Cloudflared** → name `netrush` → **Windows**.
2. Copy the command that starts `cloudflared.exe service install ey…` and run it in an **Administrator PowerShell on
   the laptop**. The tunnel shows **Healthy**.
3. **Public hostname → Add:** subdomain `api`, domain `netrush.in`, type `HTTP`, URL `localhost:8000` → Save.
4. Check <https://api.netrush.in/healthz> shows `{"ok": true}`.

## 5. Netlify: the pages at netrush.in

1. Netlify → **Add new site → Import an existing project → GitHub** → `khaasaadmi/netrush`. Leave the build settings
   empty (`netlify.toml` already says what to publish and where `/api` goes) → Deploy.
2. **Domain management → Add a domain:** `netrush.in` (and accept `www`). Netlify may warn the DNS is elsewhere:
   that's expected, the records are in Cloudflare (step 3). HTTPS is issued automatically within an hour.
3. Check <https://netrush.in> loads and <https://netrush.in/healthz> shows `{"ok": true}` (that one goes all the way
   to the laptop).

Every push to GitHub redeploys the pages by itself. The laptop updates only when you run `update.cmd`.

## 6. WhatsApp: connecting the client's Meta account

Every login code, booking message and door code goes through WhatsApp, sent directly by the server through Meta's
**WhatsApp Cloud API**. No reseller is needed (they add their own fees on top of Meta's). You need **four things**
from Meta: access to the client's business, a WhatsApp number on the API, a **permanent token**, and the
**phone number ID**.

### 6.1 Get access to the client's Meta business (no password sharing)

Never ask for the client's Facebook password. The client adds you to their business instead:

1. **Client** opens <https://business.facebook.com> → **Settings** (gear, bottom left) → **Users → People → Add**.
2. They enter **your** email, choose **Full control** (or *Partial access* with the WhatsApp account and apps
   below), and send the invite.
3. **You** accept the email invite, logged in with your own Facebook / Meta account. The client's business now
   appears in your Business Suite's business switcher (top left).

From here on, everything is done in **the client's business**, so the app, number and token all belong to them.

### 6.2 Check the business and the WhatsApp account

1. Settings → **Business info**: verification status should say **Verified** (the client has done this).
2. Settings → **Accounts → WhatsApp accounts**: there should be a WhatsApp Business Account (WABA), e.g. "NetRush".
   If there isn't one, it's created in step 6.3.
3. **The phone number for the API can't be in use on the WhatsApp or WhatsApp Business phone app.** Either use a
   new number (a fresh SIM works; it only has to receive one SMS or call), or delete the WhatsApp account on that
   phone first (WhatsApp → Settings → Account → Delete account).
   **If the number is already connected through MSG91 or another provider:** it's on the API under their app, so
   either disconnect it there first, or use a different number. Ask me if unsure.

### 6.3 Create the app and add the number

1. Go to <https://developers.facebook.com> (log in with your account) → **My Apps → Create app**.
2. Use case: **Other** → type **Business** → name `NetRush Server` → **Business portfolio: the client's business**
   → Create.
3. On the app dashboard → **Add product → WhatsApp → Set up**. Choose the client's WhatsApp Business Account (or
   create one called NetRush).
4. **WhatsApp → API Setup → Add phone number:** display name **NetRush** (must match the business), category
   *Sports & recreation*, then verify the number with the code Meta sends by SMS or call.
5. Copy the **Phone number ID** shown under the number (a long number, *not* the phone number itself) and the
   **WhatsApp Business Account ID**.
6. The display name is reviewed by Meta (usually within a day). Messages still send meanwhile, showing the number.

### 6.4 Make a permanent token (the temporary one on API Setup expires in 24 hours)

1. business.facebook.com → **Settings → Users → System users → Add** → name `netrush-server`, role **Admin**.
2. Select it → **Assign assets**:
   - **Apps** → `NetRush Server` → **Full control**
   - **WhatsApp accounts** → NetRush → **Full control**
3. **Generate new token** → app `NetRush Server` → expiry **Never** → permissions **whatsapp_business_messaging**
   and **whatsapp_business_management** → Generate.
4. **Copy the token now** (it's shown once) and keep it safe. Anyone with it can message as NetRush.

### 6.5 Add a payment method

Meta charges per template message (fractions of a rupee each in India). **WhatsApp Manager → Account tools →
Payment methods** (or Settings → Billing) → add the client's card. Without it, business-initiated messages stop
after the free allowance.

### 6.6 Create the message templates

<https://business.facebook.com/wa/manage/message-templates/> (WhatsApp Manager → Message templates) → **Create
template**, one for each row of the table in **GO-LIVE.md → "WhatsApp templates to create"**:

- **Name** exactly as listed (`door_code`, `booking_confirmed`, …), **language English**.
- **Category:** *Authentication* for `login_otp` (choose "Copy code" as the button), *Utility* for all the rest.
- Paste the text with the `{{1}}, {{2}}…` in the same positions; fill in the sample values Meta asks for.
- Start with `login_otp`, `door_code`, `booking_confirmed`, `reservation_received`. Approval is usually minutes
  to a few hours.
- The keypad sentence in `door_code` must be what guests really type on the terminal (step 7), and the same as
  `DOOR_KEYPAD_STEPS` in `.env`.

### 6.7 Put it in the server

In `C:\netrush\.env`:
```
WHATSAPP_PROVIDER=meta
WA_TOKEN=<the permanent token from 6.4>
WA_PHONE_NUMBER_ID=<the phone number ID from 6.3>
WA_LANG=en
```
Run `restart.cmd`. `WA_LANG` must match the templates' language: **English** is `en`; if you picked **English
(US)** use `en_US`.

### 6.8 Test

1. Open <https://netrush.in/portal> → Guest → enter your own WhatsApp number → **Send code**: the code arrives on
   WhatsApp within seconds. Log in with it.
2. Admin → **Messages sent** shows each message as *sent*; a *failed* row shows Meta's reason (usually a template
   name or language mismatch, or a missing payment method).
3. Team & health → **Customer messages** is green.

**Limits:** a new number can start conversations with about 250 different people a day; Meta raises this
automatically as the number is used with good quality. Customers who message NetRush first can be replied to
freely for 24 hours.

No webhook is needed: the server only sends.

## 7. ZKTeco MiniAC Plus (with the installer)

The server keeps the terminal in step by itself every 30 seconds: it adds door codes whose window is open, deletes
finished or cancelled ones, blocks or unblocks members, and reads the entry log.

**Ask the lock technician for (or to set up):**

| What | Why | Goes in |
|---|---|---|
| The terminal's **IP address**, made **fixed** in the router (DHCP reservation) | So the laptop always finds it | `ZK_IP` |
| The **port** (normally `4370`) | The connection | `ZK_PORT` |
| The **Comm Key** / communication password (Menu → Comm. → PC Connection; `0` = none) | Without it the terminal refuses the laptop | `ZK_COMM_KEY` |
| Confirmation that **PC / SDK connection over the network (TCP 4370) is on**, not only the cloud (ADMS) mode | NetRush talks to the terminal directly on the arena network | – |
| **Access group 1** = opening hours, **group 2** = no access time | Members who lapse move to 2, and back to 1 when they renew | `ZK_ACTIVE_GROUP=1`, `ZK_BLOCKED_GROUP=2` |
| Exactly **what a guest types** for a code (e.g. code, OK, code again, OK) | Printed in the door-code WhatsApp message | `DOOR_KEYPAD_STEPS` + the `door_code` template |
| A **terminal administrator** stays on the machine (their own face / PIN) | NetRush never touches administrators; it's your way in if anything goes wrong | – |
| The laptop and terminal on the **same router / network** | The laptop must reach the terminal's IP | – |

Then in `.env`: `LOCK_ENABLED=1`, `LOCK_PROVIDER=zkteco`, the values above → `restart.cmd`.

**Linking the faces that are already on the machine:** faces stay on the terminal (that's fine and intended; nothing
needs to be re-enrolled). NetRush only needs to know which terminal user ID belongs to which member:
1. Add the members in Admin → People (or with **Existing member** on launch day).
2. Admin → **Door → Check connection now**. It should say **Connected**, and list every face on the machine with its
   terminal ID and name.
3. Next to each face, choose the member it belongs to. From then on that person's door access follows their plan:
   blocked the day it lapses (their face stays enrolled), open again the moment they renew. New members later:
   enrol the face on the terminal, then link it here the same way.

1. **Access groups** (Menu → Access Control): group **1** with a time zone covering opening hours (may enter),
   group **2** with a time zone that never allows entry (lapsed members). These are `ZK_ACTIVE_GROUP=1` and
   `ZK_BLOCKED_GROUP=2`.
2. **Door codes (guests and club bookings):** 10 minutes before the slot, the server adds a temporary user whose
   user ID and password are both the 6-digit code, and sends the code on WhatsApp. The code doesn't exist on the
   terminal before that, so it can't open the door early, and it's deleted when the slot ends.
   Ask the installer **exactly what a guest types** (e.g. code, OK, code again, OK) and put those words in
   `DOOR_KEYPAD_STEPS` and in the `door_code` WhatsApp template.
3. **Monthly members** enrol their face at the desk once. Enter the user ID the terminal gives them in Admin →
   People → Edit → "User ID on the door terminal". Their access then follows their membership automatically; their
   face stays on the terminal while they're blocked.
4. Team & health → **Door terminal (ZKTeco)** is green when the last sync worked.

**Test on the real terminal before launch** (the driver was built against a simulated terminal): book a slot 15
minutes ahead, wait until 10 minutes before, type the code: the door opens. Try it 11 minutes before: it doesn't.
Then let a test member's plan lapse and check their face is refused.

**Where face data is stored:** only in the terminal's own memory, as face templates the terminal makes. It never
reaches the laptop, the database, the backups, Netlify, GitHub or any cloud: the server only knows each member's
terminal user ID. So:
- If the terminal is replaced or reset, members re-enrol (30 seconds each). Ask the installer to back up the user
  data monthly with ZKTeco's software (ZKBio / ZKAccess) or the terminal's USB download.
- Faces are biometric personal data under India's DPDP Act: take each member's written consent when enrolling
  (one line on the membership form) and delete their user on the terminal when they leave for good.

## 8. Payments: Razorpay

**While the Razorpay account is under review (test keys only):**

1. Razorpay dashboard → switch to **Test mode** → Account & Settings → **API keys** → Generate. You get
   `rzp_test_…` and a secret.
2. **Only for your own private testing:** set `PAYMENT_PROVIDER=razorpay`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`,
   `restart.cmd`. Book and pay with Razorpay's test card / UPI, cancel to check the refund appears in the test
   dashboard, renew a club membership. Team & health shows **red** while test keys are in: test payments take no
   money but mark bookings as paid.
3. **Before the public uses the site:** set `PAYMENT_PROVIDER=none` and `restart.cmd`. "Pay now" disappears;
   customers reserve and pay at the desk (cash, UPI QR, card), which is fully recorded.

**When Razorpay approves the account:**

1. Switch to **Live mode** → API keys → Generate → `rzp_live_…` and its secret.
2. **Webhooks → Add new webhook:** URL `https://netrush.in/api/payments/razorpay-webhook`, a secret you make up,
   event **payment.captured** → Save.
3. In `.env`: `PAYMENT_PROVIDER=razorpay`, the live `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`,
   `RAZORPAY_WEBHOOK_SECRET=<the secret from step 2>` → `restart.cmd`.
4. Make one real payment: book the cheapest slot (a pickleball hour), pay, cancel more than 24 hours ahead, and see the refund
   start in Razorpay.

## 9. Club membership (all sports, monthly hours)

Every club month includes **26 h badminton + 20 h pickleball + 7 h padel = 53 h** (`CLUB_HOURS_*`). A club month runs
from the start date to the day before the same date next month.

- **Selling:** Admin → **Club** → *Sell or renew*: mobile or member ID, months (1–12), amount received, cash / UPI /
  card. Prices: 1 month ₹6,000 · 3 months ₹16,000 · 6 months ₹30,000 · 12 months ₹50,000 (`CLUB_PRICES`). Add the
  person in People first; their login is created and sent on WhatsApp with the sale.
- **Serial numbers:** at the sale every club month gets one 6-digit serial per included hour, per sport (12 months
  = 636). Admin → Club → *Usage & serials* lists this month's (green = booked, grey = unused, red = expired).
- **Booking:** the member books in the portal (*Book with club hours*) or the desk books for them (Admin → Club).
  Each hour uses one serial of that sport for that club month. When a sport's hours run out, it can't be booked
  until the next club month.
- **Entry:** the booking's first serial is its door code, on the terminal only from 10 minutes before the slot until
  it ends, like a guest code. Hours of one sport can't be used for another.
- **Month end:** unused serials expire; the next month's take over. **Cancelling** at least 6 hours ahead (or by
  staff) gives the hours back; later, they're used.
- **No face entry** for club members (`CLUB_FACE_ACCESS=0`), so every visit goes through a booked hour.
- **Usage** is visible to the member (portal) and to reception and admin (Admin → Club). Reminders go out 7 days
  before the end and on the last day.

## 9b. At the desk: members, invoices and part payments

**Launch day: entering members who already paid** (mid-month, before the new system):
1. Admin → **People → + Add person**: name and WhatsApp number → Save.
2. On their row press **Existing member**: choose their plan (or *NetRush Club* and how many club months they've
   paid for, counting the current one) and the **renewal date** (the last day of what they've paid) → *Save and send
   login*. Nothing is charged.
3. They get a WhatsApp with their **member ID, a temporary password, the login link and their renewal date**. The
   same login shows once on screen, in case WhatsApp is down. At their first login they set their own password.

**Selling or renewing** (People → *Sell / renew plan* or *Enroll*; Club → *Sell or renew*):
- Pick the months; the total fills in. **Amount received now** can be less: that's a part payment. Choose cash,
  UPI QR or card.
- The system creates an **invoice** (e.g. NR-2026-0007) and sends it on WhatsApp: a new person gets the welcome
  message with their login, someone renewing gets a "renewed until …" message with the invoice link.
- What's still owed shows on their row in People as **₹… due → Collect**. Collecting sends a receipt with the new
  balance. Payments made online through Razorpay settle automatically.
- Members see all their invoices in the portal (**Invoices → View / PDF**) and can print or save them as PDF.

**Reminders** go out on WhatsApp **3 days before** a membership or club membership ends, and **on the last day**.

**Staff logins:** reception and admin log in with their **own mobile number + password**, then a 6-digit code that
arrives on that mobile's WhatsApp (once WhatsApp is connected). A leaked password alone can't be used to give out
memberships. A staff login lasts one shift (16 hours). Admin can do everything reception can, plus analytics,
downloads, staff logins and settings.

## 10. Member and academy logins

Members and academy players never sign themselves up; the desk does:

1. **Admin → People → + Add person** (WhatsApp number, name; "Referred by" if a member referred them) → Save.
2. Sell the plan, club membership or academy batch.
3. **Create login:** a window shows the **member ID** (e.g. NR-0014) and a **temporary password**, once. Give both
   to the member (or press Copy and send them on WhatsApp).
4. At netrush.in/portal → **Member / academy**, they log in and must set their own password (and can pick a
   username).
5. **Forgot password:** the desk presses **Reset password** and gives a new temporary one. Five wrong passwords lock
   the login for 15 minutes.

Guests need nothing: they book with their WhatsApp number, and log in with a 6-digit code sent on WhatsApp.

## 11. Event and party enquiries

The home page's **"Planning to hold an event?"** form (name, WhatsApp number, people, optional message) lands in
**Admin → Events** with Call / WhatsApp buttons, a status and notes. To get each enquiry on a staff phone too, set
`EVENT_NOTIFY_PHONE` and create the `event_enquiry` WhatsApp template.

- **Photo:** save a landscape lounge photo as `static/brand/events.jpg` (about 1600 px wide), push to GitHub.
- **Marketing link to the form:** `https://netrush.in/?utm_source=<agency>#event-enquiry`.

## 12. Backups

A copy of the database is saved every day into `BACKUP_DIR`; 30 days are kept. Point `BACKUP_DIR` at a folder that
leaves the laptop: a Google Drive or OneDrive folder synced on it, or a USB drive. To restore: Task Scheduler →
NetRush → End, copy a backup over `C:\netrush\data\netrush.db`, run `restart.cmd`.

## 13. Prices on the home page when the laptop is offline

The home page asks the laptop for prices, hours and contact details. If the laptop can't be reached, it shows the
last copy that browser saw, or else `static/site-info.json`, which Netlify serves. Refresh that file whenever
prices, plans, academy batches, hours, or the arena's phone or address change:
```powershell
python tools/snapshot.py
```
(run it while the laptop is online; it copies from the live site), then commit and push `static/site-info.json`.

## 14. Where logins and keys are stored, and keeping them safe

| What | Where | How it's protected |
|---|---|---|
| Staff and member passwords | `users` table in `C:\netrush\data\netrush.db` on the laptop | Only a one-way hash (PBKDF2-SHA256, 200,000 rounds, per-user salt). Nobody can read a password back, not even you |
| Who is logged in | `sessions` table, same database | Random tokens in an HttpOnly cookie, expiring automatically |
| WhatsApp login codes | `login_otps` table, same database | Hashed, valid 5 minutes, limited tries; never written to the log |
| Door codes and club serials | `door_codes` / `club_serials` tables | On the terminal only during their slot |
| Faces | The ZKTeco terminal's own memory | Never leave the terminal |
| API keys and secrets (WhatsApp token, Razorpay keys, staff default passwords, device secret) | `C:\netrush\.env` on the laptop | Readable only by Windows administrators and NetRush (`setup.ps1` sets this). Never in GitHub (git-ignored) and never on Netlify |
| Daily backups | `BACKUP_DIR` | Full copies of the database: protect that folder like the laptop itself |

Netlify, GitHub and Cloudflare hold **no customer data and no keys**: only the public pages and the code.

**Keep it safe:**
1. Give the laptop's Windows account a strong password, and turn on **BitLocker** (Settings → Privacy & security →
   Device encryption / BitLocker) so a stolen laptop reveals nothing. Save the BitLocker recovery key in the client's
   Microsoft account.
2. Keep a copy of `.env` in a **password manager owned by the client** (Bitwarden or 1Password; a "Secure note"
   with the whole file). That's the only copy outside the laptop. Never send `.env` over WhatsApp or email.
3. If `BACKUP_DIR` is a Google Drive / OneDrive folder, that account needs **two-step verification** on.
4. Editing `.env` later: open **Notepad as administrator** → File → Open `C:\netrush\.env` → save → `restart.cmd`.

## 15. Handing over to the client

Every account should **belong to the client**, with you added as a team member, so they keep control if you part
ways:

| Account | Owner | You |
|---|---|---|
| GoDaddy (domain) | Client | Delegate access if needed |
| Cloudflare (DNS, tunnel) | Client | Members → invite as Administrator |
| Netlify (pages) | Client's team | Team member |
| GitHub `khaasaadmi/netrush` | Client's account or organisation (Settings → Transfer) | Collaborator |
| Meta Business / WhatsApp | Client | Added as a person (section 6.1) |
| Razorpay | Client | Team member with a developer role |
| The laptop's Windows admin login | Client | Your own separate admin user, removable |

At handover:
1. Put the final `.env` in the client's password manager.
2. **Change every secret you've seen:** a new WhatsApp system-user token, new Razorpay keys (Regenerate), new staff
   passwords (Admin → Team & health), a new `DEVICE_SECRET`. Update `.env` and run `restart.cmd`.
3. Give the client this file, GO-LIVE.md, the admin login and the BitLocker recovery key.
4. Agree in writing who looks after updates (`update.cmd`), backups and the terminal, and how you get access for
   support (e.g. an AnyDesk / Chrome Remote Desktop session the client starts, rather than standing remote access).

## Launch-day checklist

1. <https://netrush.in/healthz> shows `{"ok": true}`.
2. Admin → **Team & health**: no red rows (staff passwords set, WhatsApp connected, terminal reachable, backup
   done; and Razorpay **not** on test keys).
3. Book a slot for later today with your own WhatsApp number: the confirmation arrives on WhatsApp.
4. 10 minutes before the slot the door code arrives; type it on the terminal and the door opens. 11 minutes
   before, it doesn't.
5. Create a login for a test member, log in with the temporary password, set a new one. Log in as a guest with a
   WhatsApp code.
6. Sell yourself a 1-month club membership, book a padel hour in the portal: padel hours left drop from 7 to 6 and
   the serial arrives 10 minutes before. Cancel a test booking more than 6 hours ahead: the hour comes back.
7. Unplug the laptop's internet for a minute: the pages show "briefly unavailable", and a member's face still
   opens the door. Reconnect.

---

## Appendix: SMS through MSG91 (switched off; only if you add SMS later)

NetRush runs on WhatsApp only. To add SMS later, every business SMS in India needs **DLT** registration:

1. **DLT entity:** register NetRush ("Principal Entity") on one operator's portal (Jio TrueConnect, Airtel DLT or
   Vi Vilpower) with PAN, GST / Udyam certificate, address proof and a letter of authorisation. One-time fee,
   1–3 working days. You get an **Entity ID**.
2. **Header:** a 6-letter sender name such as `NETRSH`, transactional / service type.
3. **Link MSG91** as your telemarketer on the portal (MSG91 support gives their telemarketer ID).
4. **Whitelist** `https://netrush.in` and your arena phone number in the portal's URL / callback section.
5. **Templates** as "Service Implicit", each changing part written `{#var#}` (texts below, `##name##` → `{#var#}`).
6. **In MSG91:** add the Entity ID and header; create a Flow (SMS template) per approved template with the
   variable names below; copy each template ID into `.env`.
7. In `.env`: `SMS_ENABLED=1`, `SMS_PROVIDER=msg91`, `MSG91_AUTHKEY`, the `MSG91_FLOW_*` IDs → `restart.cmd`.
   Customers can then choose WhatsApp or SMS.

| `.env` setting | Message | Variables |
|---|---|---|
| `MSG91_FLOW_LOGIN` | `##code## is your NetRush login code. Valid 5 minutes. Do not share it.` | code |
| `MSG91_FLOW_DOOR_CODE` | `Hi ##name##, your entry code for ##court## is ##code##. Works ##valid_from##-##valid_to##. <your keypad steps> Enjoy your game!` | name, code, court, valid_from, valid_to |
| `MSG91_FLOW_BOOKING` | `Hi ##name##, booking ##ref## confirmed: ##court##, ##when##. Your door entry code will be sent ##lead## minutes before your slot.` | name, ref, court, when, lead |
| `MSG91_FLOW_RESERVED` | `Hi ##name##, we are holding ##court##, ##when## for you (ref ##ref##, ##amount##). Confirm by ##deadline##: pay online from your booking link or call ##phone##. After that the slot is released.` | name, ref, court, when, deadline, phone, amount |
| `MSG91_FLOW_CANCELLED` | `Hi ##name##, booking ##ref## (##court##, ##when##) is cancelled. ##refund##` | name, ref, court, when, refund |
| `MSG91_FLOW_RELEASED` | `Hi ##name##, your reservation ##ref## (##court##, ##when##) was not confirmed in time and has been released. Book again any time at https://netrush.in/book` | name, ref, court, when |
| `MSG91_FLOW_REFUND` | `##amount## has been refunded for ##what##. It reaches your account in ##days##.` | amount, what, days |
| `MSG91_FLOW_MEMBERSHIP` | `Hi ##name##, your ##plan## membership ##when## (##end_date##). Renew online at https://netrush.in/portal or at the desk to keep playing.` | name, plan, end_date, when |
| `MSG91_FLOW_MEMBERSHIP_OK` | `Hi ##name##, your ##plan## is active until ##end_date##. ##access##` | name, plan, end_date, access |
| `MSG91_FLOW_ACADEMY` | `Hi ##name##, academy fees for ##batch## are paid until ##end_date## and ##when##. Please renew to continue training.` | name, batch, end_date, when |
| `MSG91_FLOW_EVENT` (to staff) | `New event enquiry from ##name## (##phone##) for ##people## people. Message: ##message##. Details in Admin > Events.` | name, phone, people, message |
| `MSG91_FLOW_REFERRAL` | `Hi ##name##, ##friend## just joined NetRush with your referral. ##amount## credit added: you now have ##credit## off your next membership payment. Thank you!` | name, friend, amount, credit |
