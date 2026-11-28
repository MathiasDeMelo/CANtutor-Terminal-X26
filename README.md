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

**2. VoiceOS plugin (one-time setup).** The plugin needs Python 3.10 or newer (`python3 --version`).
If yours is older: `brew install python@3.12`, then use `python3.12` below.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-voice.txt
.venv/bin/python test_voice.py      # with Flask running: should end with "All voice tools work."
```

**3. Install the plugin in VoiceOS.** This repo folder is the plugin (`voiceos.integration.json`).
In VoiceOS: **Settings → Agent Mode → Integrations → Install from folder**, choose this folder, approve.
Older VoiceOS versions: **Settings → Integrations → Custom Integrations → Add**, with the launch command
`/bin/bash /full/path/to/CANtutor-Terminal-X26/start_voice_plugin.sh`.
After changing `voice_server.py`, press **Reload** on the integration.

**4. Use it.** Keep Flask running, open the web page, click **Talk to VoiceOS**, and say:
"I'm in Grade 10, I took MTH1W, SNC1W and ENL1W, and I want to study engineering." Then: "What if I skip Functions?"
The roadmap on the page updates within 2 seconds.

### How voice reaches the page

VoiceOS → `voice_server.py` (plugin) → Flask `POST /api/plan` with `"source": "voice"` → Flask remembers it at
`GET /api/latest` → the page polls every 2 s and draws the same roadmap. University program requirements in
`data/sample_programs.json` (served at `GET /api/programs`) are a **sample, not official**.

## Demo

[Add a short walkthrough and a live link if the app is deployed.]
