"""Flask API for the course planner."""

import json
from pathlib import Path

from flask import Flask, request, send_from_directory

from .catalogue import COURSES, subject_for
from .roadmap import build_roadmap, focus_roadmap
from .what_if import compare_roadmaps

ROOT = Path(__file__).resolve().parents[1]
app = Flask(__name__, static_folder=str(ROOT / "static"))

# University programs and the Grade 12 courses they require (sample data for now).
# Shared by the web page and the VoiceOS plugin so both show the same roadmap.
PROGRAMS = json.loads((ROOT / "data" / "sample_programs.json").read_text(encoding="utf-8"))

# The most recent request that came from VoiceOS. The web page polls
# GET /api/latest and rebuilds the roadmap when "id" changes.
LATEST_VOICE = {"id": 0, "request": None}


@app.get("/")
def index():
    return send_from_directory(ROOT / "templates", "index.html")


def is_course_list(value):
    return isinstance(value, list) and all(
        isinstance(code, str) and code.strip() for code in value
    )


def normalize_codes(codes):
    return {code.strip().upper() for code in codes}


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


@app.get("/api/programs")
def programs():
    return {"programs": PROGRAMS["programs"], "sample": True}


@app.get("/api/latest")
def latest():
    if LATEST_VOICE["request"] is None:
        return {"error": "No voice plan yet."}, 404
    return LATEST_VOICE


@app.post("/api/plan")
def plan():
    profile = request.get_json(silent=True)
    if not isinstance(profile, dict):
        return {"error": "Send a JSON object with grade, completed, and interests."}, 400

    grade = profile.get("grade")
    completed = profile.get("completed")
    interests = profile.get("interests")

    if type(grade) is not int or grade not in range(9, 13):
        return {"error": "grade must be an integer from 9 to 12."}, 400
    if not is_course_list(completed):
        return {"error": "completed must be an array of course codes."}, 400
    if not isinstance(interests, str) or not interests.strip():
        return {"error": "interests must be a non-empty string."}, 400

    if profile.get("source") == "voice":
        LATEST_VOICE["id"] += 1
        LATEST_VOICE["request"] = profile

    completed_codes = normalize_codes(completed)
    interest = interests.strip().casefold()
    if "planned" not in profile and "previous_planned" not in profile:
        roadmap = build_roadmap(grade, completed_codes)
        return {"roadmap": focus_roadmap(roadmap, interest), "impact": []}

    planned = profile.get("planned")
    previous_planned = profile.get("previous_planned", [])
    if not is_course_list(planned):
        return {"error": "planned must be an array of course codes."}, 400
    if not is_course_list(previous_planned):
        return {"error": "previous_planned must be an array of course codes."}, 400

    planned_codes = normalize_codes(planned)
    previous_codes = normalize_codes(previous_planned)
    revised = build_roadmap(grade, completed_codes, planned_codes)
    previous = build_roadmap(grade, completed_codes, previous_codes)
    impact = compare_roadmaps(previous, revised)
    visible_codes = planned_codes | previous_codes | {row["code"] for row in impact}
    return {"roadmap": focus_roadmap(revised, interest, visible_codes), "impact": impact}
