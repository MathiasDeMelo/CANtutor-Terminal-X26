"""Build and focus the roadmap for Grades 9–12."""

from .catalogue import COURSES, subject_for
from .eligibility import meets_prerequisites


def project_credits(rules, credits, allow_unknown=False):
    """Find planned courses that can be taken in some order within this grade."""
    pending = set(rules)
    while pending:
        reachable = {
            code for code in pending
            if meets_prerequisites(rules[code], credits)
            or (allow_unknown and rules[code] is None)
        }
        if not reachable:
            break
        credits.update(reachable)
        pending -= reachable


def build_roadmap(grade, completed, planned=None, *, in_progress=()):
    roadmap = []
    projected = set(completed)
    possible = set(completed)
    active_courses = {
        code: COURSES[code]["grade"]
        for code in in_progress
        if code in COURSES and COURSES[code]["grade"] is not None
        and not COURSES[code].get("history_only")
    }
    for course_grade in range(grade, 13):
        candidates = {
            code: course
            for code, course in COURSES.items()
            if course["grade"] == course_grade
            and code not in completed
            and not course.get("history_only")
        }
        active_credits = {code for code, year in active_courses.items() if year <= course_grade}
        projected.update(active_credits)
        possible.update(active_credits)
        if planned:
            rules = {code: candidates[code].get("options") for code in planned & candidates.keys()}
            project_credits(rules, projected)
            project_credits(rules, possible, allow_unknown=True)

        for code, course in candidates.items():
            options = course.get("options")
            if code in active_courses:
                status = "in_progress"
            elif options is None:
                status = "unknown"
            elif meets_prerequisites(options, completed):
                status = "eligible"
            elif planned is None and not active_courses:
                status = "conditional"
            elif meets_prerequisites(options, projected):
                status = "available_if_planned"
            elif meets_prerequisites(options, possible):
                status = "unknown"
            else:
                status = "blocked"

            required = dict.fromkeys(credit for option in options or [] for credit in option)
            row = {
                "grade": course_grade,
                "code": code,
                "name": course["name"],
                "status": status,
                "requires": list(required),
                "prerequisite_options": options,
            }
            if status == "unknown":
                row["prerequisite_label"] = course.get("label", "Check with guidance")
                row["prerequisite_note"] = (
                    "Ask which prerequisite applies to this course."
                    if options is None
                    else "Confirm the requirements for your planned prerequisite courses with guidance."
                )
            if "note" in course:
                row["prerequisite_note"] = course["note"]
                if "source" in course:
                    row["prerequisite_source"] = course["source"]
            roadmap.append(row)

    return roadmap


def focus_roadmap(roadmap, interests, extra_codes=()):
    if interests == "all":
        return roadmap

    aliases = {
        "computing": "computer studies",
        "computer science": "computer studies",
        "math": "mathematics",
        "maths": "mathematics",
        "gym": "health and physical education",
    }
    search = aliases.get(interests, interests)
    selected = set()
    for row in roadmap:
        code = row["code"]
        label = f'{code} {row["name"]} {subject_for(code)}'
        if search in label.casefold():
            selected.add(code)
    if not selected and not COURSES.get(interests.upper(), {}).get("history_only"):
        return roadmap

    selected.update(extra_codes)
    by_code = {row["code"]: row for row in roadmap}
    pending = list(selected)
    while pending:
        row = by_code.get(pending.pop())
        if row:
            additional = set(row["requires"]) - selected
            selected.update(additional)
            pending.extend(additional)
    return [row for row in roadmap if row["code"] in selected]
