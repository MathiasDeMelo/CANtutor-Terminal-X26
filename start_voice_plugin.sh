#!/bin/bash
# Runs the GCai voice server (started by launch.ts). Needs only the Mac's built-in python3.
cd "$(dirname "$0")" || exit 1
PYTHON="$(command -v python3 || echo /usr/bin/python3)"
exec "$PYTHON" voice_server.py
