"""Find Ontario programs whose published course requirements a student can meet."""

import json
import re
from pathlib import Path

from .catalogue import COURSES
from .roadmap import build_roadmap

CATALOGUE = json.loads(
    (Path(__file__).resolve().parents[1] / "data" / "postsecondary_programs.json")
    .read_text(encoding="utf-8")
)


def matches_interest(program, interest):
    terms = re.findall(r"[^\W_]+", interest.casefold())
    if terms == ["all"]:
        return True
    searchable = " ".join((program["program"], program["institution"], *program["fields"]))
    words = set(re.findall(r"[^\W_]+", searchable.casefold()))
    return bool(terms) and all(term in words for term in terms)


def count_senior_credits(codes, streams=("U", "M")):
    return sum(
        COURSES.get(code, {}).get("grade") == 12 and code.endswith(streams)
        for code in codes
    )


def program_matches(completed, in_progress, planned, interest):
    roadmap = build_roadmap(12, completed, planned, in_progress=in_progress)
    reachable = {
        row["code"] for row in roadmap
        if row["code"] in planned and row["status"] in {"eligible", "available_if_planned"}
    }
    enrolled = {
        code for code in in_progress
        if code in COURSES and not COURSES[code].get("history_only")
    }
    available = completed | enrolled | reachable
    senior_completed = count_senior_credits(completed)
    senior_available = count_senior_credits(available)
    u_completed = count_senior_credits(completed, ("U",))
    u_available = count_senior_credits(available, ("U",))
    matches = []

    for program in CATALOGUE["programs"]:
        credit_minimum = program.get("minimum_grade12_um", 0)
        u_minimum = program.get("minimum_grade12_u", 0)
        if (
            not matches_interest(program, interest)
            or senior_available < credit_minimum or u_available < u_minimum
        ):
            continue

        remaining = []
        for requirement in program["course_requirements"]:
            options = requirement["options"]
            count = requirement.get("count", 1)
            if len(available.intersection(options)) < count:
                break
            needed = count - len(completed.intersection(options))
            if needed > 0:
                remaining.append({
                    "label": requirement["label"],
                    "count": needed,
                    "options": [code for code in options if code in available - completed],
                })
        else:
            senior_remaining = max(0, credit_minimum - senior_completed)
            u_remaining = max(0, u_minimum - u_completed)
            matches.append({
                **program,
                "status": (
                    "meets_if_plan_completed" if remaining or senior_remaining or u_remaining
                    else "meets_course_requirements"
                ),
                "remaining_requirements": remaining,
                "remaining_grade12_um": senior_remaining,
                "remaining_grade12_u": u_remaining,
            })

    matches.sort(key=lambda match: (
        match["status"] != "meets_course_requirements", match["institution"], match["program"],
    ))
    return {
        "matches": matches,
        "basis": "published_course_requirements",
        "catalogue_coverage": CATALOGUE["coverage"],
        "catalogue_size": len(CATALOGUE["programs"]),
    }
