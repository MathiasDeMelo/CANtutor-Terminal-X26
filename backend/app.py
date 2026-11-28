"""Flask API for the course planner."""

from flask import Flask, request

from .catalogue import COURSES, subject_for
from .course_history import infer_course_history
from .postsecondary import program_matches
from .roadmap import build_roadmap, focus_roadmap
from .what_if import compare_roadmaps

app = Flask(__name__)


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


def read_student(profile):
    if not isinstance(profile, dict):
        raise ValueError("Send a JSON object with grade, completed, and interests.")
    grade = profile.get("grade")
    interests = profile.get("interests")
    if type(grade) is not int or grade not in range(9, 13):
        raise ValueError("grade must be an integer from 9 to 12.")
    completed = course_codes(profile, "completed")
    if not isinstance(interests, str) or not interests.strip():
        raise ValueError("interests must be a non-empty string.")
    in_progress = course_codes(profile, "in_progress", []) - completed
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
