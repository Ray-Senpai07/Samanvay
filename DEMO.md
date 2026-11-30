# SAMANVAY · 3-minute demo script

## Before you go on stage (10 min before)

1. In `.env`, set `ESCALATION_SECONDS=20` (short enough to wait on stage). Restart the server.
2. Build and run prod mode:
   ```bash
   cd frontend && npm run build
   cd ../backend && uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
3. Start an HTTPS tunnel (see below) and open the link on **one phone** (judges can use their own).
4. Laptop: open `/command` in one tab and `/audit` in a second tab.
5. Phone: open `/field`, pick **Volunteer Ramesh**, and use "Add to Home Screen" (shows it's installable).
6. On `/command`, press **Reset all data** twice so you start clean.
7. Backup plan: if the Wi-Fi dies, the **Run demo scenario** button does the whole story by itself.

---

## The script

### 0:00–0:25 · The problem
> "June 2025, Saradhabali, Puri. There were cameras. There was AI surveillance. People still died, because the alert didn't reach the right officer in time, and nobody could later prove who knew what, when.
> Detection is not enough. SAMANVAY is the coordination and accountability layer: alerts reach the right officer, must be acknowledged, escalate automatically if ignored, and leave a tamper-proof record."

### 0:25–1:05 · Loop 1: report → assign → nobody answers → auto-escalation
1. **Phone (Ramesh):** tap **Medical**, sector **Saradhabali**, **High**, type or 🎤 speak "elderly man fainted near barricade 3", **Send report**.
   > "One tap from a volunteer. It's on the control-room map instantly."
2. **Laptop `/command`:** the pin appears. On the card, **Assign → Sector Officer**.
   > "The Sector Officer gets a WhatsApp-style alert, and a countdown starts."
3. Point at **"Escalates to SP Puri in 18s"**. Don't touch anything.
   > "Now imagine he's stuck in the crowd and doesn't respond…"
4. The countdown hits zero → card shows **Level 1: SP Puri**, new message in the feed: *"ESCALATED to you… NOT acknowledged by Sector Officer within 20s"*.
   > "No human had to notice. The system escalated it itself. If the SP ignores it too, it goes to the Collector."

### 1:05–1:30 · Officer acknowledges from the field
1. **Phone:** Switch user → **SP Puri** → **My tasks** → **Acknowledge**.
2. **Laptop:** card turns **Acknowledged**; the countdown stops.
   > "Acknowledged from the ground. The escalation stops, and the time it took is on record."

### 1:30–1:55 · Works with no network
1. **Phone:** turn on **airplane mode**. Switch to Ramesh. Report **Lost child** at Balagandi.
2. Show **"Saved offline, sync pending"** and the **1 pending** badge.
   > "On Yatra day the mobile network collapses. The app keeps working: the report waits in the phone's outbox."
3. Turn airplane mode **off** → it flips to **Synced** and the pin appears on the laptop.
   > "When the signal returns, it syncs in order, with no duplicates. The record keeps both the phone's time and the server's time."

### 1:55–2:20 · Density → automatic alert
1. **Laptop:** drag the **Saradhabali** density slider up through amber and orange to **above 5** (red).
   > "Here a slider stands in for the CCTV crowd count. The moment density crosses the critical line…"
2. A **Density alert** incident appears, auto-assigned with its own countdown.
   > "…an incident is created and enters the same escalation chain. Detection now plugs into accountability."

### 2:20–2:55 · The tamper-proof record (the closer)
1. **Laptop `/audit`:** press **Verify chain** → green **VALID**.
   > "Every action you just saw is sealed with the fingerprint of the action before it."
2. Press **Simulate tampering**. Read the message: someone changed *who was assigned* directly in the database.
   > "Say after an inquiry someone quietly rewrites who was responsible…"
3. Press **Verify chain** → red **BROKEN at entry N**, row highlighted.
   > "…the chain breaks at exactly that entry. History can't be rewritten silently."

### 2:55–3:00 · Close
> "SAMANVAY: the right officer, in time, on the record. Thank you."

**If something breaks on stage:** press **Run demo scenario** on `/command`. It plays the whole story automatically (density rising, alert acknowledged, medical report ignored → auto-escalated to SP → resolved → tamper), with a step-by-step log on screen. Then go to `/audit` and press **Verify chain**.

Optional extra if a judge asks "what about checklists?": on the phone open **Checklist**, mark **Emergency exit routes clear = Not OK**, submit → a new incident appears, and **Download report** on `/command` gives the PDF with audit hashes.

---

## Share with judges over HTTPS

Service workers (offline mode, install to home screen) need **HTTPS**, except on `localhost`. Pick one option:

### Option A: Cloudflare quick tunnel (free, no account)
```bash
# install: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
cloudflared tunnel --url http://localhost:8000
```
It prints a `https://something.trycloudflare.com` link. Open `/field` on phones and `/command` on the laptop.

### Option B: ngrok (free account)
```bash
ngrok http 8000
```
Use the `https://….ngrok-free.app` link. The first visit shows an ngrok warning page; click through.

### Option C: Free host (Render.com, always-on link)
- New **Web Service** → connect your GitHub repo
- **Build command:**
  `pip install -r backend/requirements.txt && cd frontend && npm ci && npm run build`
- **Start command:**
  `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Environment: `ESCALATION_SECONDS=20`, `DEMO_MODE=true`
- Note: free instances sleep when idle (first load is slow) and the SQLite file resets on redeploy. That's fine for a demo. Open the link 2 minutes before you present.

### Same Wi-Fi without a tunnel?
`http://<laptop-ip>:8000` works for everything **except** offline mode and install (no HTTPS). Use a tunnel for the offline part of the demo.

## Checklist before judging
- [ ] Sector coordinates verified in `backend/app/seed.py` (they're placeholders)
- [ ] Odia labels reviewed by a native speaker (`frontend/src/i18n/strings.js`)
- [ ] `ESCALATION_SECONDS` short (15–20) for the demo
- [ ] Phone opened `/field` once **online** (so the app and its data are cached) before trying airplane mode
- [ ] Data reset right before going on stage
