#!/bin/bash
# Started by VoiceOS (see voiceos.integration.json). Runs the GCai voice server.
# Uses the project's .venv if it exists (needs Python 3.10+ with mcp and requests installed),
# otherwise the system python3.
cd "$(dirname "$0")" || exit 1
if [ -x ".venv/bin/python" ]; then
  exec .venv/bin/python voice_server.py
fi
exec python3 voice_server.py
