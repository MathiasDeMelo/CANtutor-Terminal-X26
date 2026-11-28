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

Run the Flask backend from a checkout containing the planner (currently `Mathias'-branch`):

```powershell
python -m pip install Flask
python -B -m flask --app backend.app run
```

Then, from the checkout containing `voice_server.py`, install the VoiceOS tool dependencies and test the connection:

```powershell
python -m pip install -r requirements-voice.txt
python -B test_voice.py
```

In VoiceOS, add a custom integration and use this command to launch it. Replace the example path with the path to your checkout:

```text
python "C:\path\to\voice_server.py"
```

If VoiceOS cannot find Python, use the full path printed by `(Get-Command python).Source` as the command. Use Agent Mode for the integration. Keep Flask running while testing. The VoiceOS tools use `http://127.0.0.1:5000` by default. To connect a different planner, set `FLASK_URL` in the environment used to launch the tool. [VoiceOS custom integration guide](https://www.voiceos.com/guide/build-mcp-integration)

The voice tools use the shared planner API for all calculations. The VoiceOS process holds the current voice profile and plan for its session. Connecting this state to the browser roadmap requires a shared session between the browser and VoiceOS.

## Demo

[Add a short walkthrough and a live link if the app is deployed.]
