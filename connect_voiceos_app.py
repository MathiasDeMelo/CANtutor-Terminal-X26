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
SKIP = ("CANtutor-Terminal-X26", "VoiceOS.app", ".backup-", "/Library/Caches/", "/.Trash/", "node_modules")
CREATE_APPS = Path.home() / "Library/Application Support/VoiceOS/custom-mcps"   # where VoiceOS Create saves apps


def find_app_folder():
    """Newest voiceos.integration.json on this Mac that isn't ours or built into VoiceOS."""
    candidates = [m for m in CREATE_APPS.glob("*/voiceos.integration.json") if not any(p in str(m) for p in SKIP)]
    if candidates:
        return max(candidates, key=lambda m: m.stat().st_mtime).parent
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

    backups = REPO / ".voiceos-backups"
    backups.mkdir(exist_ok=True)
    backup = backups / (folder.name + ".backup-" + time.strftime("%H%M%S"))
    shutil.copytree(folder, backup)
    print(f"Backup saved: {backup}")

    # Keep VoiceOS's identity for the app (id, publisher, name, icon) so it stays installed;
    # take everything else (tools, description, permissions) from our plugin.
    manifest = {**OURS}
    for key in ("id", "publisher", "name", "icon"):
        if key in theirs:
            manifest[key] = theirs[key]
    # Keep VoiceOS's own startup (e.g. run.sh, which runs server.ts with VoiceOS's bun).
    manifest["runtime"] = theirs.get("runtime") or {"kind": "local-mcp", "command": "bun", "args": ["server.ts"]}
    (folder / "voiceos.integration.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Copy the voice server INTO the app folder: macOS blocks VoiceOS from reading files on
    # the Desktop (privacy protection), but VoiceOS's own app folder is always readable.
    # It only needs voice_server.py + the manifest; it reaches Flask over the network.
    runtime_dir = folder / "gcai"
    runtime_dir.mkdir(exist_ok=True)
    shutil.copy2(REPO / "voice_server.py", runtime_dir / "voice_server.py")
    shutil.copy2(REPO / "voiceos.integration.json", runtime_dir / "voiceos.integration.json")

    # server.ts: VoiceOS runs this with its own bun; it starts the Python voice server.
    (folder / "server.ts").write_text(
        "// Written by connect_voiceos_app.py: runs the GCai voice server (copied into ./gcai).\n"
        'const server = Bun.spawn(["/usr/bin/python3", `${import.meta.dir}/gcai/voice_server.py`], {\n'
        '  stdin: "inherit",\n  stdout: "inherit",\n  stderr: "inherit",\n});\n'
        "process.exit(await server.exited);\n",
        encoding="utf-8",
    )
    print("Copied voice server into", runtime_dir)
    print("After changing voice_server.py, run this script again and restart VoiceOS.")
    print("Connected. Tools:", ", ".join(tool["name"] for tool in manifest["tools"]))
    print("Now in VoiceOS: Apps -> Custom -> My Apps -> the app -> Reload.")


if __name__ == "__main__":
    main()
