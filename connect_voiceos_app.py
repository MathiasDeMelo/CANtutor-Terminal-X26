"""Turn an app made with VoiceOS "Create" into the GCai planner plugin.

VoiceOS 0.1.43 hides "Install from folder", so we let Create make an app folder
(VoiceOS then knows and loads it) and replace what it runs with our voice server.

    python3 connect_voiceos_app.py              # finds the newest Create app automatically
    python3 connect_voiceos_app.py /path/to/app # or point at the app folder

Then in VoiceOS: Apps -> Custom -> My Apps -> the app -> Reload.
A backup of the original app folder is kept next to it.
"""

import json
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
OURS = json.loads((REPO / "voiceos.integration.json").read_text(encoding="utf-8"))
SKIP = ("CANtutor-Terminal-X26", "VoiceOS.app", ".backup-", "/Library/Caches/", "/.Trash/")


def find_app_folder():
    """Newest voiceos.integration.json on this Mac that isn't ours or built into VoiceOS."""
    candidates = []
    for root in (Path.home(), Path("/private/var/folders")):
        try:
            for manifest in root.rglob("voiceos.integration.json"):
                if not any(part in str(manifest) for part in SKIP):
                    candidates.append(manifest)
        except (PermissionError, OSError):
            continue
    if not candidates:
        return None
    return max(candidates, key=lambda m: m.stat().st_mtime).parent


def main():
    folder = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else find_app_folder()
    if not folder or not (folder / "voiceos.integration.json").is_file():
        sys.exit("No VoiceOS app folder found. Save the app in VoiceOS first (Apps -> Custom -> My Apps).")

    theirs = json.loads((folder / "voiceos.integration.json").read_text(encoding="utf-8"))
    print(f"Found VoiceOS app: {theirs.get('name')} ({theirs.get('id')})\n  at {folder}")

    backup = folder.with_name(folder.name + ".backup-" + time.strftime("%H%M%S"))
    shutil.copytree(folder, backup)
    print(f"Backup saved: {backup}")

    # Keep VoiceOS's identity for the app (id, publisher, name, icon) so it stays installed;
    # take everything else (tools, description, permissions) from our plugin.
    manifest = {**OURS}
    for key in ("id", "publisher", "name", "icon"):
        if key in theirs:
            manifest[key] = theirs[key]
    manifest["runtime"] = {"kind": "local-mcp", "command": "bun", "args": ["server.ts"]}
    (folder / "voiceos.integration.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # server.ts: VoiceOS runs this with its own bun; it starts our Python voice server.
    (folder / "server.ts").write_text(
        "// Written by connect_voiceos_app.py: runs the GCai voice server from the project repo.\n"
        f'const server = Bun.spawn(["/bin/bash", {json.dumps(str(REPO / "start_voice_plugin.sh"))}], {{\n'
        '  stdin: "inherit",\n  stdout: "inherit",\n  stderr: "inherit",\n});\n'
        "process.exit(await server.exited);\n",
        encoding="utf-8",
    )
    print("Connected. Tools:", ", ".join(tool["name"] for tool in manifest["tools"]))
    print("Now in VoiceOS: Apps -> Custom -> My Apps -> the app -> Reload.")


if __name__ == "__main__":
    main()
