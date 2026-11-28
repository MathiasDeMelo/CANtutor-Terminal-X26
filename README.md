# CANtutorTerminal X26

Our three-person team's project for [Terminal X26](https://events.cantutor.ai/), CANtutor AI's six-hour web app hackathon at Toronto Metropolitan University on November 28, 2026.

## Team

- Mathias De Melo
- Lincoln Fiser
- Kyler Quesnel

## Challenge

The organizers will reveal the problem statement on event day.

## Project

[Add the app name and explain in one sentence who it helps and what it does.]

## Tech Stack

[List the languages, frameworks, and APIs used.]

## Run Locally

Everything runs on one Mac: the Flask backend, the web page, and the VoiceOS plugin.

**1. Backend + web page** (from the repo folder):

```bash
python3 -m pip install flask
python3 -m flask --app backend.app run --port 5001
```

Open http://localhost:5001. Port 5001 because macOS AirPlay Receiver uses 5000.

**2. Connect the VoiceOS plugin (one time).** VoiceOS 0.1.43 hides "Install from folder", so:
in VoiceOS go to **Apps → Custom → Create**, make any small app (e.g. "Pathways course planner"), then run

```bash
python3 connect_voiceos_app.py
```

It finds that app (in `~/Library/Application Support/VoiceOS/custom-mcps/`), backs it up to `.voiceos-backups/`,
and makes it run `voice_server.py` (copied into the app folder, because macOS blocks VoiceOS from reading the Desktop).
Then quit and reopen VoiceOS. Run the script again after every change to `voice_server.py` or the manifest.
No pip installs: the plugin uses the Mac's built-in `python3`. Check it without VoiceOS: `python3 test_voice.py`.

Optional: to let **Talk to VoiceOS** open the chat by itself, allow the app running Flask (Terminal or VS Code) in
**System Settings → Privacy & Security → Accessibility**. Otherwise the page shows the shortcut (Control + Option, twice).

**3. Use it.** Keep Flask running and open http://localhost:5001. Click **Talk to VoiceOS**: the page scrolls to the
voice screen and opens VoiceOS. Say: "I'm in Grade 10, I took MTH1W, SNC1W and ENL1W, and I want to study engineering."
"What VoiceOS heard" fills in on the page. Say "I'm done, build my roadmap" (or click **Build my roadmap**),
then ask "What if I skip Functions?" and the graph updates within 2 seconds.

### How voice reaches the page

VoiceOS → `voice_server.py` (plugin) → Flask `POST /api/plan` with `"source": "voice"` → Flask remembers it at
`GET /api/latest` → the page polls every 2 s and draws the same roadmap. University programs and their published
course requirements come from `data/postsecondary_programs.json` (served at `GET /api/programs?interest=...`).
When the student says they're done, VoiceOS calls `build_roadmap` → `POST /api/voice/done` → the page builds the roadmap.

## Demo

[Add a short walkthrough and a live link if the app is deployed.]
