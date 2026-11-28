"""VoiceOS MCP tools backed by CANtutor's Flask planner."""

import os
import re
import sys

import requests
from mcp.server.fastmcp import FastMCP

FLASK_URL = os.environ.get("FLASK_URL", "http://127.0.0.1:5000").rstrip("/")
TIMEOUT = 10

mcp = FastMCP("cantutor")
STUDENT = {}


def call_flask(method, path, payload=None):
    try:
        response = requests.request(method, f"{FLASK_URL}{path}", json=payload, timeout=TIMEOUT)
    except requests.exceptions.Timeout:
        return None, "The planner is taking too long to respond. Please try again."
    except requests.exceptions.RequestException:
        return None, "I can't reach the planner. Check that the CANtutor backend is running."

    if response.status_code == 404:
        return None, "This server is missing the planner endpoint. Start the latest CANtutor backend."
    try:
        data = response.json()
    except ValueError:
        return None, "The planner sent an unreadable response."
    if not isinstance(data, dict):
        return None, "The planner sent an unreadable response."
    if not response.ok:
        return None, data.get("error") or "The planner couldn't handle that request."
    return data, None


def course_label(course):
    group = f"Grade {course['grade']}" if course.get("grade") else f"Level {course['level']}"
    return f"{course['name']} ({course['code']}, {group})"


def matching_courses(catalogue, query, grade=None):
    query = query.strip().casefold()
    matches = [
        course for course in catalogue
        if grade is None or course.get("grade") == grade
    ]
    exact = [
        course for course in matches
        if query in (course["code"].casefold(), course["name"].casefold())
    ]
    return exact or [
        course for course in matches
        if query in course["name"].casefold() or query in course["code"].casefold()
    ]


def resolve_course(catalogue, query, for_plan=False):
    query = query.strip()
    grade_match = re.match(r"grade\s+(9|10|11|12)\s+", query, re.IGNORECASE)
    grade = int(grade_match[1]) if grade_match else None
    name = query[grade_match.end():] if grade_match else query
    matches = matching_courses(catalogue, name, grade)
    if for_plan:
        matches = [
            course for course in matches
            if not course.get("history_only") and course.get("grade") is not None
        ]
    if not matches:
        return None, f"I couldn't find an available course matching {query}. Check the course code."
    if len(matches) > 1:
        choices = "; ".join(course_label(course) for course in matches[:5])
        return None, f"Which course code did you mean? I found {choices}."
    return matches[0], None


def prerequisite_text(options):
    if not options:
        return ""
    if len(options) > 3:
        return "one of the prerequisite options shown in the roadmap"
    return " or ".join(" and ".join(option) for option in options)


def describe_course(row):
    status = row["status"]
    if status == "unknown":
        label = row.get("prerequisite_label", "Check with guidance")
        note = row.get("prerequisite_note")
        return f"{label}. {note}" if note else label
    if status == "eligible":
        return "you meet the prerequisites"
    required = prerequisite_text(row.get("prerequisite_options"))
    if status == "available_if_planned":
        return f"available if you complete {required or 'the planned prerequisite'}"
    if status == "blocked":
        return f"blocked on this plan; it requires {required or 'a prerequisite'}"
    return f"requires {required}" if required else status


def summarize(data):
    roadmap = data.get("roadmap", [])
    if not roadmap:
        return "I couldn't find any upcoming courses for that request."
    examples = [
        f"Grade {row['grade']} {row['name']} ({row['code']}): {describe_course(row)}."
        for row in roadmap[:5]
    ]
    if len(roadmap) > 5:
        examples.append(f"The planner found {len(roadmap)} courses. Ask about a course code to narrow it down.")
    return " ".join(examples)


def summarize_change(data):
    changes = data.get("impact", [])
    if not changes:
        return "This change would leave the other courses' eligibility unchanged."
    by_code = {row["code"]: row for row in data.get("roadmap", [])}
    examples = []
    for change in changes[:5]:
        row = by_code.get(change["code"], change)
        examples.append(f"{row.get('name', row['code'])} ({row['code']}): {describe_course(row)}.")
    if len(changes) > 5:
        examples.append(f"{len(changes)} courses are affected in total.")
    return " ".join(examples)


@mcp.tool()
def find_courses(query: str, grade: int | None = None) -> str:
    """Search Ontario courses by name or code. Use this before a plan change when a code is unclear."""
    if not query.strip():
        return "Tell me a course name or code to look up."
    data, error = call_flask("GET", "/api/courses")
    if error:
        return error
    matches = matching_courses(data["courses"], query, grade)
    if not matches:
        return "I couldn't find a matching course."
    return "; ".join(course_label(course) for course in matches[:5]) + "."


@mcp.tool()
def plan_courses(
    grade: int, completed_courses: list[str], interests: str = "",
    planned_courses: list[str] | None = None,
) -> str:
    """Start a roadmap with the student's grade, completed course codes and optional planned course codes.

    Use find_courses to check codes if the student knows only a name. Use a course code
    in interests for a focused answer, or use a subject such as mathematics.
    """
    if grade not in range(9, 13):
        return "Which grade are you in, from Grade 9 to Grade 12?"
    profile = {
        "grade": grade,
        "completed": [code.strip().upper() for code in completed_courses],
        "interests": interests.strip() or "all",
        "planned": [code.strip().upper() for code in (planned_courses or [])],
    }
    data, error = call_flask("POST", "/api/plan", profile)
    if error:
        return error
    STUDENT.update(profile)
    return summarize(data)


@mcp.tool()
def what_if(change: str, course: str, replace_with: str = "", apply_change: bool = False) -> str:
    """Compare adding, skipping or swapping future courses after plan_courses.

    Prefer course codes. For swap, provide the replacement course. Preview hypothetical
    changes and set apply_change to true only when the student asks to make the change.
    """
    if not STUDENT:
        return "Start with your grade and completed courses so I can build your roadmap."
    change = change.strip().casefold()
    if change not in {"add", "skip", "swap"}:
        return "Do you want to add, skip or swap a course?"
    if not course.strip():
        return "Which course are you asking about?"
    if change == "swap" and not replace_with.strip():
        return f"What course would you like to take instead of {course}?"

    catalogue, error = call_flask("GET", "/api/courses")
    if error:
        return error
    target, error = resolve_course(catalogue["courses"], course, for_plan=True)
    if error:
        return error
    code = target["code"]
    previous = STUDENT["planned"]
    revised = previous.copy()

    if change == "add":
        added = target
    else:
        if code not in revised:
            return f"{course_label(target)} isn't in your current plan."
        revised.remove(code)
        added = None
        if change == "swap":
            added, error = resolve_course(catalogue["courses"], replace_with, for_plan=True)
            if error:
                return error

    if added:
        code = added["code"]
        if added["grade"] < STUDENT["grade"] or code in STUDENT["completed"]:
            return f"{course_label(added)} can't be added to the upcoming grades in this plan."
        if code not in revised:
            revised.append(code)
    data, error = call_flask("POST", "/api/plan", {
        **STUDENT, "planned": revised, "previous_planned": previous,
    })
    if error:
        return error
    if apply_change:
        STUDENT["planned"] = revised
    return summarize_change(data)


@mcp.tool()
def mark_course_completed(course: str) -> str:
    """Record a course the student says they completed in the current VoiceOS session."""
    if not STUDENT:
        return "Start with your grade and completed courses so I can build your roadmap."
    if not course.strip():
        return "Which course did you complete?"
    catalogue, error = call_flask("GET", "/api/courses")
    if error:
        return error
    target, error = resolve_course(catalogue["courses"], course)
    if error:
        return error
    code = target["code"]
    if code not in STUDENT["completed"]:
        STUDENT["completed"].append(code)
    if code in STUDENT["planned"]:
        STUDENT["planned"].remove(code)
    return f"I've recorded {course_label(target)} as completed for this session."


if __name__ == "__main__":
    print(f"CANtutor VoiceOS starting with planner at {FLASK_URL}", file=sys.stderr, flush=True)
    mcp.run(transport="stdio")
