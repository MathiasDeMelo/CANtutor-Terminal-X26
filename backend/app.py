"""Flask API for the course planner."""

import json
import re
import subprocess
import sys
from pathlib import Path

from flask import Flask, request, send_from_directory

from .catalogue import COURSES, subject_for
from .course_history import infer_course_history
from .graduation import graduation_checklist, read_requirements
from .postsecondary import CATALOGUE as PROGRAM_CATALOGUE, matches_interest, program_matches
from .roadmap import build_roadmap, focus_roadmap
from .what_if import compare_roadmaps

ROOT = Path(__file__).resolve().parents[1]
app = Flask(__name__, static_folder=str(ROOT / "static"))

# The most recent request that came from VoiceOS. The web page polls
# GET /api/latest and shows / builds the roadmap when "id" changes.
LATEST_VOICE = {"id": 0, "request": None}
MAX_GOAL_PROGRAMS = 4   # keep the roadmap readable


@app.get("/")
def index():
    return send_from_directory(ROOT / "templates", "index.html")


def is_course_list(value):
    return isinstance(value, list) and all(
        isinstance(code, str) and code.strip() for code in value
    )


def normalize_codes(codes):
    return {code.strip().upper() for code in codes}


def course_codes(profile, field, default=None):
    value = profile.get(field, default)
    if not is_course_list(value):
        raise ValueError(f"{field} must be an array of course codes.")
    return normalize_codes(value)


def read_course_profile(profile):
    grade = profile.get("grade")
    if type(grade) is not int or grade not in range(9, 13):
        raise ValueError("grade must be an integer from 9 to 12.")
    completed = course_codes(profile, "completed")
    in_progress = course_codes(profile, "in_progress", []) - completed
    return grade, completed, in_progress


def read_student(profile):
    if not isinstance(profile, dict):
        raise ValueError("Send a JSON object with grade, completed, and interests.")
    grade, completed, in_progress = read_course_profile(profile)
    interests = profile.get("interests")
    if not isinstance(interests, str) or not interests.strip():
        raise ValueError("interests must be a non-empty string.")
    exceptions = course_codes(profile, "prerequisite_exceptions", [])
    return grade, completed, interests.strip().casefold(), in_progress, exceptions


@app.get("/api/courses")
def courses():
    return {"courses": [
        {
            "code": code,
            "name": course["name"],
            "grade": course["grade"],
            "subject": subject_for(code),
            **({"history_only": True} if course.get("history_only") else {}),
            **({"level": course["level"]} if "level" in course else {}),
            **({"pathway": course["pathway"]} if course.get("pathway") else {}),
        }
        for code, course in COURSES.items()
    ]}


def program_summary(program):
    return {
        "id": program["id"],
        "name": program["program"],
        "institution": program["institution"],
        "credential": program.get("credential"),
        "fields": program.get("fields", []),
        "source": program.get("source"),
        "requirements": [
            {"label": r["label"], "options": r["options"], "count": r.get("count", 1)}
            for r in program["course_requirements"]
        ],
    }


@app.get("/api/programs")
def programs():
    """Programs for the roadmap goal, from the sourced postsecondary catalogue.
    Matches all words of the goal first, then any word; at most a few, one per school."""
    goal = (request.args.get("interest") or "all").strip().casefold() or "all"
    catalogue = PROGRAM_CATALOGUE["programs"]
    if goal == "all":   # undecided: one program from each of a few popular areas
        found = [next((p for p in catalogue if matches_interest(p, area) and p["course_requirements"]), None)
                 for area in ("engineering", "computer science", "nursing", "business")]
        found = [p for p in found if p]
    else:
        found = [p for p in catalogue if matches_interest(p, goal)]
    if not found and goal != "all":
        words = [w for w in re.findall(r"[^\W_]+", goal) if len(w) > 2]
        found = [p for p in catalogue if any(matches_interest(p, w) for w in words)]
    picked, schools = [], set()
    for program in found:
        if program["institution"] in schools or not program["course_requirements"]:
            continue
        schools.add(program["institution"])
        picked.append(program_summary(program))
        if len(picked) == MAX_GOAL_PROGRAMS:
            break
    return {"programs": picked, "matched": len(found), "checked_on": PROGRAM_CATALOGUE.get("checked_on")}


@app.get("/api/latest")
def latest():
    if LATEST_VOICE["request"] is None:
        return {"error": "No voice plan yet."}, 404
    return LATEST_VOICE


@app.post("/api/voice/done")
def voice_done():
    """VoiceOS says the student finished talking: the page builds the roadmap."""
    if LATEST_VOICE["request"] is None:
        return {"error": "No voice plan yet."}, 404
    LATEST_VOICE["id"] += 1
    LATEST_VOICE["request"] = {**LATEST_VOICE["request"], "done": True}
    return LATEST_VOICE


# VoiceOS starts a hands-free Agent conversation when its Agent shortcut is double-tapped
# (two taps within 500 ms). A web page can't press keys, but this local backend can:
# it sends exact low-level key events (macOS only; the app running Flask needs
# Accessibility permission). The page falls back to showing the shortcut.
VOICEOS_CONFIG = Path.home() / "Library/Application Support/VoiceOS/config.json"
# VoiceOS key name -> (macOS key code, modifier flag)
MODIFIER_KEYS = {
    "control-left": (59, 0x40000), "control-right": (62, 0x40000), "control": (59, 0x40000),
    "option-left": (58, 0x80000), "option-right": (61, 0x80000), "option": (58, 0x80000),
    "command-left": (55, 0x100000), "command-right": (54, 0x100000), "command": (55, 0x100000),
    "shift-left": (56, 0x20000), "shift-right": (60, 0x20000), "shift": (56, 0x20000),
}


def voiceos_agent_keys():
    try:
        shortcuts = json.loads(VOICEOS_CONFIG.read_text())["settings"]["keyboardShortcuts"]
        keys = next(s["keys"] for s in shortcuts if s.get("mode") == 3)   # mode 3 = Agent
        if keys and all(key in MODIFIER_KEYS for key in keys):
            return keys
    except (OSError, ValueError, KeyError, StopIteration):
        pass
    return ["control-left", "option-left"]


def double_tap_script(keys):
    """JavaScript for Automation: press and release the keys twice, 150 ms apart."""
    presses, releases, flags = [], [], 0
    for key in keys:
        code, flag = MODIFIER_KEYS[key]
        flags |= flag
        presses.append(f"send({code}, true, {flags});")
    for key in reversed(keys):
        code, flag = MODIFIER_KEYS[key]
        flags &= ~flag
        releases.append(f"send({code}, false, {flags});")
    return f"""
        ObjC.import("CoreGraphics");
        function send(code, down, flags) {{
          const e = $.CGEventCreateKeyboardEvent(null, code, down);
          $.CGEventSetType(e, 12);      // modifier key changed
          $.CGEventSetFlags(e, flags);
          $.CGEventPost(0, e);
        }}
        function tap() {{ {" ".join(presses)} delay(0.06); {" ".join(releases)} }}
        tap(); delay(0.15); tap();"""


@app.post("/api/voice/start")
def voice_start():
    keys = voiceos_agent_keys()
    label = " + ".join(key.split("-")[0].capitalize() for key in keys)
    if sys.platform != "darwin":
        return {"started": False, "shortcut": label, "error": "Only works on macOS."}
    try:
        result = subprocess.run(["osascript", "-l", "JavaScript", "-e", double_tap_script(keys)],
                                capture_output=True, text=True, timeout=6)
    except (OSError, subprocess.TimeoutExpired) as err:
        return {"started": False, "shortcut": label, "error": str(err)}
    if result.returncode != 0:
        return {"started": False, "shortcut": label, "error": result.stderr.strip()}
    return {"started": True, "shortcut": label}


@app.post("/api/plan")
def plan():
    profile = request.get_json(silent=True)
    try:
        grade, completed, interest, in_progress, exceptions = read_student(profile)
        comparing = "planned" in profile or "previous_planned" in profile
        planned = course_codes(profile, "planned") if comparing else None
        previous = course_codes(profile, "previous_planned", []) if comparing else None
    except ValueError as error:
        return {"error": str(error)}, 400

    if profile.get("source") == "voice":
        LATEST_VOICE["id"] += 1
        LATEST_VOICE["request"] = profile

    roadmap = build_roadmap(grade, completed, planned, in_progress=in_progress)
    impact = []
    visible_codes = set(in_progress)
    if comparing:
        baseline = build_roadmap(grade, completed, previous, in_progress=in_progress)
        impact = compare_roadmaps(baseline, roadmap)
        visible_codes.update(planned | previous)
        visible_codes.update(row["code"] for row in impact)

    result = {"roadmap": focus_roadmap(roadmap, interest, visible_codes), "impact": impact}
    if grade == 12:
        result["course_history"] = infer_course_history(completed, in_progress, exceptions)
    return result


@app.post("/api/graduation")
def graduation():
    profile = request.get_json(silent=True)
    try:
        if not isinstance(profile, dict):
            raise ValueError("Send a JSON object with grade, grade9_start_year, and completed.")
        grade, completed, in_progress = read_course_profile(profile)
        planned = course_codes(profile, "planned", []) - completed
        requirements = read_requirements(profile)
    except ValueError as error:
        return {"error": str(error)}, 400

    return graduation_checklist(grade, completed, in_progress, planned, requirements)


@app.post("/api/postsecondary/matches")
def postsecondary_matches():
    profile = request.get_json(silent=True)
    try:
        grade, completed, interest, in_progress, exceptions = read_student(profile)
        if grade != 12:
            raise ValueError("Postsecondary matching is available for Grade 12 profiles.")
        planned = course_codes(profile, "planned", [])
    except ValueError as error:
        return {"error": str(error)}, 400

    result = program_matches(completed, in_progress, planned, interest)
    result["course_history"] = infer_course_history(completed, in_progress, exceptions)
    return result
