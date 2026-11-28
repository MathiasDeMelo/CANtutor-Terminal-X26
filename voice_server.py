"""VoiceOS plugin (MCP server) for GCai, backed by the Flask planner.

VoiceOS starts this file (see voiceos.integration.json) and calls its tools when
the student talks. It builds the SAME pathway as the web page:

    courses the student needs  ->  Grade 10 -> 11 -> 12  ->  university program

All prerequisite decisions come from Flask (POST /api/plan). Program requirements
come from Flask (GET /api/programs). This file only picks which courses form the
path and turns the result into short spoken sentences.

The final request of every tool call is sent with "source": "voice", so Flask
records it at GET /api/latest and the web page redraws the same roadmap.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# Only the Python standard library: works with the Mac's built-in python3 (3.9),
# nothing to pip install. VoiceOS talks to this file over stdin/stdout (MCP).

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "voiceos.integration.json").read_text(encoding="utf-8"))

# VoiceOS can set FLASK_URL from the plugin's Configure screen; empty means "use the default".
# Port 5001 because macOS AirPlay Receiver already uses 5000.
FLASK_URL = (os.environ.get("FLASK_URL") or "http://127.0.0.1:5001").rstrip("/")
TIMEOUT = 8   # VoiceOS asks for ~8 s timeouts on outgoing requests

TOOLS = {}        # tool name -> Python function, filled by @tool
STUDENT = {}      # what we remember during one conversation: grade, completed, goal, skipped
CACHE = {}        # catalogue + programs, fetched once


def tool(function):
    """Register a function as a VoiceOS tool. Its description and inputs live in voiceos.integration.json."""
    TOOLS[function.__name__] = function
    return function


def log(*args):
    print(*args, file=sys.stderr, flush=True)   # never stdout: stdout carries the MCP messages


# ---------- Talking to Flask ----------

def call_flask(method, path, payload=None):
    """Returns (data, error_sentence); exactly one is None."""
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        f"{FLASK_URL}{path}", data=body, method=method, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as err:          # Flask answered with 4xx/5xx
        status, raw = err.code, err.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        log("Flask unreachable at", FLASK_URL)
        return None, "I can't reach the planner. Check that the GCai backend is running."

    if status == 404:
        return None, "This server is missing the planner endpoint. Start the latest GCai backend."
    try:
        data = json.loads(raw)
    except ValueError:
        return None, "The planner sent an unreadable response."
    if not isinstance(data, dict):
        return None, "The planner sent an unreadable response."
    if status >= 400:
        return None, data.get("error") or "The planner couldn't handle that request."
    return data, None


def load_reference_data():
    """Course catalogue and university programs, fetched once per session."""
    if "courses" not in CACHE:
        data, error = call_flask("GET", "/api/courses")
        if error:
            return error
        CACHE["courses"] = data["courses"]
        CACHE["by_code"] = {course["code"]: course for course in data["courses"]}
    return None


# ---------- Finding courses by what the student says ----------

def course_label(course):
    group = f"Grade {course['grade']}" if course.get("grade") else f"Level {course['level']}"
    return f"{course['name']} ({course['code']}, {group})"


def matching_courses(catalogue, query, grade=None):
    query = query.strip().casefold()
    matches = [course for course in catalogue if grade is None or course.get("grade") == grade]
    exact = [course for course in matches if query in (course["code"].casefold(), course["name"].casefold())]
    return exact or [
        course for course in matches
        if query in course["name"].casefold() or query in course["code"].casefold()
    ]


# Everyday words students say -> words in the official course names
SPOKEN_NAMES = {
    "calculus": "calculus and vectors", "calc": "calculus and vectors",
    "advanced functions": "advanced functions", "data management": "mathematics of data management",
    "data": "mathematics of data management", "math": "mathematics", "maths": "mathematics",
    "comp sci": "computer science", "cs": "computer science", "coding": "computer science",
    "programming": "computer science", "bio": "biology", "chem": "chemistry",
}
STREAM_RANK = {"U": 0, "M": 1, "D": 2, "W": 2, "C": 3, "O": 4, "P": 5, "E": 6, "L": 7}
# The everyday course in each subject (ENG4U, not a specialised English) wins ties
COMMON_CODES = {"ENG", "ENL", "MHF", "MCV", "MDM", "MCR", "MPM", "MTH", "SPH", "SCH", "SBI", "SNC", "ICS", "ICD"}


def resolve_course(query, student_grade=None):
    """'MCR3U', 'functions', 'grade 12 physics' -> the most likely catalogue course. Never asks back:
    prefers courses on the current path, then university prep (U, then M), then the highest
    grade the student could have taken. Returns (course, error_sentence)."""
    query = query.strip()
    if query.upper() in CACHE["by_code"]:
        return CACHE["by_code"][query.upper()], None
    if re.fullmatch(r"[A-Za-z]{3}[0-9][A-Za-z0-9]", query):
        # A real-looking code that isn't in the catalogue (e.g. an older code like ENG1D):
        # pass it through, Flask still checks it against prerequisites.
        return {"code": query.upper(), "name": query.upper(), "grade": None}, None

    text = re.sub(r"\b(grade|gr)\.?\s*(9|10|11|12)\b", "", query, flags=re.IGNORECASE)
    grade_match = re.search(r"\b(?:grade|gr)\.?\s*(9|10|11|12)\b", query, re.IGNORECASE)
    grade = int(grade_match[1]) if grade_match else None
    name = re.sub(r"\s+", " ", text).strip(" ,.").casefold()
    name = SPOKEN_NAMES.get(name, name)

    matches = matching_courses(CACHE["courses"], name, grade)
    if not matches:
        matches = matching_courses(CACHE["courses"], name.split(" ")[0], grade) if name else []
    matches = [c for c in matches if c.get("grade")]          # real grade 9-12 courses only
    if student_grade:
        matches = [c for c in matches if c["grade"] <= student_grade] or matches
    if not matches:
        return None, f"I couldn't find a course called {query}."

    on_path = STUDENT.get("chain", ())
    def rank(course):
        return (
            course["code"] not in on_path,
            course["name"].casefold() != name,                 # exact name first
            course["code"][:3] not in COMMON_CODES,            # everyday course first
            STREAM_RANK.get(course["code"][-1], 9),           # university prep first
            -course["grade"],                                  # highest grade first
            course["code"],
        )
    return sorted(matches, key=rank)[0], None


# ---------- Building the pathway (same rules as static/app.js) ----------

def programs_for(goal):
    """Real Ontario programs for the goal, with published course requirements (GET /api/programs).
    Returns (programs, error_sentence)."""
    goal = goal or "all"
    if goal not in CACHE.setdefault("programs", {}):
        data, error = call_flask("GET", "/api/programs?interest=" + urllib.parse.quote(goal))
        if error:
            return None, error
        CACHE["programs"][goal] = data["programs"]
    return CACHE["programs"][goal], None


def choose_codes(requirement, completed):
    """Course(s) to plan for a requirement group: taken first, then university-prep, then listed order."""
    def rank(code):
        if code in completed:
            return 0
        if code in CACHE["by_code"] and is_university_route(code):
            return 1 if code[:3] in COMMON_CODES else 2      # everyday course (ENG4U) before EAE4U
        return 3
    return sorted(requirement["options"], key=rank)[: requirement.get("count", 1)]


def is_university_route(code):
    pathway = CACHE["by_code"].get(code, {}).get("pathway")
    return not pathway or re.search(r"university|academic|open", pathway, re.IGNORECASE) is not None


def course_grade(code, rows):
    if code in rows:
        return rows[code]["grade"]
    return CACHE["by_code"].get(code, {}).get("grade")


def build_chain(required, rows, completed):
    """Walk back from the program requirements. For alternatives, pick one:
    completed > university route > first listed. Grade 9 and ungraded courses are left out."""
    chain = set()
    stack = list(required)
    while stack:
        code = stack.pop()
        if code in chain:
            continue
        grade = course_grade(code, rows)
        if grade is None or grade < 10:
            continue
        chain.add(code)
        if code in completed or code not in rows:
            continue
        options = rows[code].get("prerequisite_options") or []
        if not options:
            continue
        pick = (
            next((o for o in options if all(c in completed for c in o)), None)
            or next((o for o in options if all(is_university_route(c) and (c in rows or c in CACHE["by_code"]) for c in o)), None)
            or options[0]
        )
        stack.extend(pick)
    return chain


def course_state(code, rows, completed, grade, skipped):
    if code in completed:
        return "done"
    if code in skipped:
        return "skipped"
    row = rows.get(code)
    if not row:
        return "missing" if (course_grade(code, rows) or 0) < grade else "unknown"
    if row["status"] == "blocked":
        return "blocked"
    if row["status"] == "unknown":
        return "unknown"
    return "ok"


LOST = {"blocked", "missing", "skipped"}


def build_pathway():
    """Ask Flask about the student's path. Returns (result, error_sentence)."""
    grade, completed = STUDENT["grade"], STUDENT["completed"]
    programs, error = programs_for(STUDENT["goal"])
    if error:
        return None, error
    if not programs:
        return None, (f"I couldn't find university programs for {STUDENT['goal']} yet. "
                      "Try a goal like engineering, computer science, nursing or business.")
    required = {code for program in programs for r in program["requirements"] for code in choose_codes(r, set(completed))}
    base = {"grade": grade, "completed": completed, "interests": "all"}

    first, error = call_flask("POST", "/api/plan", base)
    if error:
        return None, error
    first_rows = {row["code"]: row for row in first["roadmap"]}
    chain = build_chain(required, first_rows, set(completed))
    planned = sorted(code for code in chain if code in first_rows and code not in completed)
    STUDENT["chain"] = chain
    STUDENT["skipped"] = [code for code in STUDENT["skipped"] if code in planned]

    # Final request: marked as voice so the web page shows the same roadmap
    plan, error = call_flask("POST", "/api/plan", {
        **base,
        "planned": [code for code in planned if code not in STUDENT["skipped"]],
        "previous_planned": planned,
        "goal": STUDENT["goal"] or "all",
        "source": "voice",
    })
    if error:
        return None, error

    rows = {row["code"]: row for row in plan["roadmap"]}
    states = {code: course_state(code, rows, set(completed), grade, set(STUDENT["skipped"])) for code in chain}
    def possible(code):
        return code in completed or states.get(code, "missing") not in LOST
    results = [
        {**program, "missing": [r["label"] for r in program["requirements"]
                                if sum(possible(c) for c in r["options"]) < r.get("count", 1)]}
        for program in programs
    ]
    return {"rows": rows, "states": states, "programs": results, "impact": plan.get("impact", [])}, None


# ---------- Turning the pathway into speech ----------

def name_of(code, rows=None):
    if rows and code in rows:
        return rows[code]["name"]
    return CACHE["by_code"].get(code, {}).get("name", code)


def join_words(items, word="and"):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + f" {word} " + items[-1]


def program_sentence(results):
    open_programs = [p["name"] for p in results if not p["missing"]]
    blocked = [p for p in results if p["missing"]]
    parts = []
    if open_programs:
        parts.append(f"{join_words(open_programs)} {'is' if len(open_programs) == 1 else 'are'} open")
    for program in blocked:
        parts.append(f"{program['name']} is blocked because you'd be missing "
                     f"{join_words(program['missing'])}")
    return "Right now " + join_words(parts) + "."


def speak_path(result):
    rows, states = result["rows"], result["states"]
    sentences = []
    if len(result["programs"]) == 1:
        program = result["programs"][0]
        sentences.append(f"Here's your path to {program['name']}.")
    else:
        sentences.append(f"I found {len(result['programs'])} matching programs. Here are the courses that lead there.")
    todo = [code for code, state in states.items() if state in ("ok", "unknown")]
    for grade in sorted({course_grade(code, rows) for code in todo}):
        names = sorted({name_of(code, rows) for code in todo if course_grade(code, rows) == grade})
        sentences.append(f"In Grade {grade}: {join_words(names)}.")
    missing = sorted(code for code, state in states.items() if state == "missing")
    if missing:
        sentences.append(f"You haven't taken {join_words(name_of(c, rows) for c in missing)} yet, which blocks some later courses.")
    sentences.append(program_sentence(result["programs"]))
    sentences.append("Tell me when you're done, and I'll build your roadmap on the screen.")
    return " ".join(sentences)


def speak_short(result):
    """Two short sentences for the demo: what's left, and what's blocking (if anything)."""
    states, rows = result["states"], result["rows"]
    programs = result["programs"]
    def label(code):
        return f"Grade {course_grade(code, rows)} {name_of(code, rows)}"
    needs = [label(c) for c in sorted(states, key=lambda c: (course_grade(c, rows), c)) if states[c] not in ("done", "missing")]
    missing = [label(c) for c in sorted(states) if states[c] == "missing"]
    open_programs = [p for p in programs if not p["missing"]]

    if len(programs) > 1:   # undecided: keep it to one short summary
        return (f"I mapped {join_words(p['name'] for p in programs)}. "
                f"{len(open_programs)} of {len(programs)} are open for you right now. Your roadmap is on the screen.")
    if len(programs) == 1:
        target = programs[0]["name"]
        if len(needs) > 5:   # long path (Grade 10/11): summarise, name only the first year
            first_grade = needs[0].split(" ")[1]
            this_year = [n.split(" ", 2)[2] for n in needs if n.split(" ")[1] == first_grade]
            years = 13 - STUDENT["grade"]
            first = (f"For {target}, you have {len(needs)} courses over the next {years} years, "
                     f"starting with Grade {first_grade} {join_words(this_year)}.")
        elif needs:
            first = f"For {target}, you still need {join_words(needs)}."
        else:
            first = f"You already have every course {target} asks for."
        if open_programs:
            second = "You're on track."
        elif missing:
            second = f"Right now it's blocked because you haven't taken {join_words(missing)}."
        else:
            second = f"Right now it's blocked: it also needs {join_words(programs[0]['missing'])}."
    else:
        names = join_words(p["name"] for p in programs)
        first = (f"For {names}, you still need {join_words(needs)}." if needs
                 else f"You have the courses for {names}.")
        second = f"{len(open_programs)} of {len(programs)} are open right now"
        second += f", because you haven't taken {join_words(missing)}." if missing and len(open_programs) < len(programs) else "."
    return f"{first} {second} Your roadmap is on the screen."


def speak_status(result):
    programs = result["programs"]
    open_count = sum(not p["missing"] for p in programs)
    if len(programs) == 1:
        p = programs[0]
        return (f"{p['name']} is still open." if open_count
                else f"{p['name']} is now blocked; it needs {join_words(p['missing'])}.")
    return f"{open_count} of {len(programs)} programs are still open."


# ---------- Tools VoiceOS can call ----------

@tool
def plan_courses(grade: int, completed_courses: list[str] = None, goal: str = "") -> str:
    """Build the student's roadmap to a university program and show it on the screen right away.
    Call this IMMEDIATELY with whatever the student said, in one go - never ask follow-up questions.
    Example: "I'm in grade 12, I took grade 12 physics, calculus and English, I want engineering"
    -> grade=12, completed_courses=["grade 12 physics", "calculus", "grade 12 English"], goal="engineering".
    completed_courses: course names or codes as the student said them (can be empty).
    goal: what they want to study (empty if undecided)."""
    if grade not in (9, 10, 11, 12):
        grade = 12 if grade and grade > 12 else 10
    grade = max(grade, 10)
    error = load_reference_data()
    if error:
        return error

    STUDENT.clear()
    STUDENT.update(grade=grade, completed=[], goal=(goal or "").strip(), skipped=[])
    unknown = []
    for spoken in completed_courses or []:
        course, error = resolve_course(spoken, student_grade=grade)
        if error:
            unknown.append(spoken)
        elif course["code"] not in STUDENT["completed"]:
            STUDENT["completed"].append(course["code"])

    # Taking a course means its prerequisites were taken too (Grade 12 Physics -> Grade 11 Physics...)
    expanded, _ = call_flask("POST", "/api/history/expand", {"completed": STUDENT["completed"]})
    if expanded:
        STUDENT["completed"] = expanded["completed"]

    result, error = build_pathway()
    if error:
        return error
    call_flask("POST", "/api/voice/done", {})          # the page builds the roadmap now
    reply = speak_short(result)
    if unknown:
        reply += f" I skipped {join_words(unknown)} because I couldn't match it to a course."
    return reply


@tool
def what_if(change: str, course: str) -> str:
    """Show what happens to the student's roadmap if they skip a course, or take back
    a course they skipped. Use for follow-ups like 'What if I skip Functions?' or
    'Okay, I'll take Chemistry after all'.
    change must be 'skip' or 'add'. course is a course code or name."""
    if not STUDENT:
        return "First tell me your grade, the courses you've taken, and what you want to study."
    change = change.strip().casefold()
    if change not in ("skip", "add"):
        return "I can show what happens if you skip a course, or add one back. Which course?"
    error = load_reference_data()
    if error:
        return error
    target, error = resolve_course(course, student_grade=STUDENT["grade"])
    if error:
        return error
    code = target["code"]

    if change == "skip":
        if code not in STUDENT["chain"] or code in STUDENT["completed"]:
            return f"{target['name']} isn't one of the courses left on your path, so skipping it changes nothing."
        if code not in STUDENT["skipped"]:
            STUDENT["skipped"].append(code)
    elif code in STUDENT["skipped"]:
        STUDENT["skipped"].remove(code)

    result, error = build_pathway()
    if error:
        return error

    if change == "add":
        return f"Okay, {target['name']} is back on your path. " + speak_status(result)
    blocked = sorted(
        row["code"] for row in result["impact"]
        if row["status"] == "blocked" and row["code"] in result["states"]
    )
    rows = result["rows"]
    effect = (f" blocks {join_words(f'Grade {course_grade(c, rows)} {name_of(c, rows)}' for c in blocked)}"
              if blocked else " doesn't block any later course")
    skipped_name = f"Grade {target['grade']} {target['name']}" if target.get("grade") else target["name"]
    return f"Skipping {skipped_name}{effect}. " + speak_status(result) + " It's marked on the screen."


@tool
def mark_course_completed(course: str) -> str:
    """Record a course the student says they already finished, then update the roadmap.
    Use when the student says something like 'I also took Chemistry'."""
    if not STUDENT:
        return "First tell me your grade, the courses you've taken, and what you want to study."
    error = load_reference_data()
    if error:
        return error
    target, error = resolve_course(course)
    if error:
        return error
    if target["code"] not in STUDENT["completed"]:
        STUDENT["completed"].append(target["code"])
    result, error = build_pathway()
    if error:
        return error
    return f"Got it, I've added {target['name']}. " + speak_status(result)


@tool
def build_roadmap() -> str:
    """Build the student's roadmap on the web page. Use when the student says they're done,
    finished, ready, or asks to build or show their roadmap."""
    if not STUDENT:
        return "First tell me your grade, the courses you've taken, and what you want to study."
    data, error = call_flask("POST", "/api/voice/done", {})
    if error:
        return error
    return "Done! Your roadmap is on the screen now. You can click any course to see what skipping it would change."


@tool
def find_courses(query: str) -> str:
    """Look up Ontario high school courses by name or code. Use when the student
    isn't sure of a course's exact name or code."""
    if not query.strip():
        return "Tell me a course name or code to look up."
    error = load_reference_data()
    if error:
        return error
    matches = matching_courses(CACHE["courses"], query)
    if not matches:
        return "I couldn't find a matching course."
    return "; ".join(course_label(course) for course in matches[:5]) + "."


# ---------- MCP over stdio: how VoiceOS talks to this file ----------
# Each line on stdin is one JSON-RPC message from VoiceOS; we answer with one line on stdout.

def handle(message):
    method = message.get("method")
    params = message.get("params") or {}
    if method == "initialize":
        return {
            "protocolVersion": params.get("protocolVersion", "2025-03-26"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "gcai", "version": MANIFEST["version"]},
            "instructions": (
                "You are a guidance counsellor. As soon as the student mentions their grade, courses "
                "or what they want to study, call plan_courses with what they said. Never ask "
                "follow-up or clarifying questions; guess sensibly. Keep answers to two short sentences. "
                "If the student ends with \"I'm done\" or \"that's it\", that just means their sentence is "
                "finished: act on what they said right away (plan_courses, or what_if for a change)."
            ),
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [
            {key: spec[key] for key in ("name", "title", "description", "inputSchema") if key in spec}
            for spec in MANIFEST["tools"]
        ]}
    if method == "tools/call":
        function = TOOLS.get(params.get("name"))
        if function is None:
            raise LookupError(f"Unknown tool {params.get('name')}")
        try:
            text = function(**(params.get("arguments") or {}))
            return {"content": [{"type": "text", "text": text}], "isError": False}
        except Exception as err:                   # never crash the plugin mid-conversation
            log("Tool error:", repr(err))
            return {"content": [{"type": "text", "text": "Sorry, something went wrong with that request."}], "isError": True}
    raise LookupError(f"Method not found: {method}")


def serve():
    log(f"GCai VoiceOS plugin starting, planner at {FLASK_URL}")
    for line in sys.stdin:
        if not line.strip():
            continue
        message = json.loads(line)
        if "id" not in message:                    # notifications (e.g. "initialized") need no answer
            continue
        try:
            reply = {"jsonrpc": "2.0", "id": message["id"], "result": handle(message)}
        except LookupError as err:
            reply = {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": str(err)}}
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    serve()
