"""Suggest earlier credits from courses a Grade 12 student has started."""

from .catalogue import COURSES
from .eligibility import meets_prerequisites

GRADE_12_ENGLISH = {"ENG4U", "ENG4C", "ENG4E", "EAE4U", "EAE4C", "EAE4E"}


def infer_course_history(completed, in_progress, exceptions):
    checks = []
    suggested = set()

    for code in sorted((completed | in_progress) - exceptions):
        course = COURSES.get(code, {})
        options = course.get("options")
        if course.get("grade") != 12 or not options:
            continue

        label = (
            "Grade 11 English"
            if code in GRADE_12_ENGLISH
            else f"Prerequisite for {course['name']}"
        )
        if meets_prerequisites(options, completed):
            status = "confirmed"
        elif course.get("allows_concurrent_prerequisite"):
            status = "confirm_timing"
        else:
            status = "inferred_met"
            shared = set.intersection(*(set(option) for option in options))
            suggested.update(shared - completed - in_progress)

        checks.append({
            "course": code,
            "label": label,
            "status": status,
            "options": options,
        })

    return {"checks": checks, "suggested_completed": sorted(suggested)}
