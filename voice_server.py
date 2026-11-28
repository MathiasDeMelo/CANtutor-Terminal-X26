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


def resolve_course(query):
    """'MCR3U', 'functions' or 'grade 11 functions' -> a catalogue course, or an error sentence."""
    query = query.strip()
    if query.upper() in CACHE["by_code"]:
        return CACHE["by_code"][query.upper()], None
    if re.fullmatch(r"[A-Za-z]{3}[0-9][A-Za-z0-9]", query):
        # A real-looking code that isn't in the catalogue (e.g. an older code like ENG1D):
        # pass it through, Flask still checks it against prerequisites.
        return {"code": query.upper(), "name": query.upper(), "grade": None}, None
    grade_match = re.match(r"grade\s+(9|10|11|12)\s+", query, re.IGNORECASE)
    grade = int(grade_match[1]) if grade_match else None
    name = query[grade_match.end():] if grade_match else query
    matches = matching_courses(CACHE["courses"], name, grade)

    # Prefer courses on the student's current path ("skip functions" -> MCR3U, not MCF3M)
    on_path = [course for course in matches if course["code"] in STUDENT.get("chain", ())]
    matches = on_path or matches
    if not matches:
        return None, f"I couldn't find a course matching {query}. Could you say the course code?"
    if len(matches) > 1:
        choices = "; ".join(course_label(course) for course in matches[:4])
        return None, f"Which one did you mean? I found {choices}."
    return matches[0], None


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
        return 1 if code in CACHE["by_code"] and is_university_route(code) else 2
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
    open_programs = [f"{p['name']} at {p['institution']}" for p in results if not p["missing"]]
    blocked = [p for p in results if p["missing"]]
    parts = []
    if open_programs:
        parts.append(f"{join_words(open_programs)} {'is' if len(open_programs) == 1 else 'are'} open")
    for program in blocked:
        parts.append(f"{program['name']} at {program['institution']} is blocked because you'd be missing "
                     f"{join_words(program['missing'])}")
    return "Right now " + join_words(parts) + "."


def speak_path(result):
    rows, states = result["rows"], result["states"]
    sentences = []
    if len(result["programs"]) == 1:
        program = result["programs"][0]
        sentences.append(f"Here's your path to {program['name']} at {program['institution']}.")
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


# ---------- Tools VoiceOS can call ----------

@tool
def plan_courses(grade: int, completed_courses: list[str], goal: str = "") -> str:
    """Build the student's high school roadmap to a university program and show it on screen.
    Use when the student says their grade, the courses they've finished, and what they
    want to study (for example engineering or computer science). completed_courses can be
    course codes or names and can be empty. goal can be empty if the student is undecided."""
    if grade not in (10, 11, 12):
        return "Which grade are you in: 10, 11 or 12?"
    error = load_reference_data()
    if error:
        return error

    completed = []
    for spoken in completed_courses or []:
        course, error = resolve_course(spoken)
        if error:
            return error
        completed.append(course["code"])

    STUDENT.clear()
    STUDENT.update(grade=grade, completed=completed, goal=goal.strip(), skipped=[])
    result, error = build_pathway()
    return error or speak_path(result)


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
    target, error = resolve_course(course)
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
        return f"Okay, {target['name']} is back on your path. " + program_sentence(result["programs"])
    blocked = sorted(
        row["code"] for row in result["impact"]
        if row["status"] == "blocked" and row["code"] in result["states"]
    )
    rows = result["rows"]
    effect = (f" blocks {join_words(f'Grade {course_grade(c, rows)} {name_of(c, rows)}' for c in blocked)}"
              if blocked else " doesn't block any later course")
    skipped_name = f"Grade {target['grade']} {target['name']}" if target.get("grade") else target["name"]
    return f"Skipping {skipped_name}{effect}. " + program_sentence(result["programs"]) + " I've marked it on the screen."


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
    return f"Got it, I've added {target['name']}. " + program_sentence(result["programs"])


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
