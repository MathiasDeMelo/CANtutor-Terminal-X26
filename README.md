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

**2. Install the VoiceOS plugin (one time).** This repo folder *is* the plugin (`voiceos.integration.json`).
Nothing to pip install: the plugin uses only the Mac's built-in `python3`, started by VoiceOS's own bun (`launch.ts`).
In VoiceOS open the apps/integrations screen, choose **Install from folder**, pick this repo folder, and approve.
After changing `voice_server.py` or the manifest, press **Reload** on the integration.

Check the plugin without VoiceOS (Flask must be running): `python3 test_voice.py` should end with "All voice tools work."

**3. Use it.** Keep Flask running and open http://localhost:5001. Click **Talk to VoiceOS**: the page scrolls to the
voice screen and opens VoiceOS. Say: "I'm in Grade 10, I took MTH1W, SNC1W and ENL1W, and I want to study engineering."
"What VoiceOS heard" fills in on the page. Click **Build my roadmap**, then ask "What if I skip Functions?" and the
graph updates within 2 seconds.

### How voice reaches the page

VoiceOS → `voice_server.py` (plugin) → Flask `POST /api/plan` with `"source": "voice"` → Flask remembers it at
`GET /api/latest` → the page polls every 2 s and draws the same roadmap. University program requirements in
`data/sample_programs.json` (served at `GET /api/programs`) are a **sample, not official**.

## Demo

[Add a short walkthrough and a live link if the app is deployed.]
