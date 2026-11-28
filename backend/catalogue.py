"""Load Ontario course metadata and separately sourced prerequisite rules."""

import csv
import io
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
SUBJECTS = {
    "A": "Arts",
    "B": "Business Studies",
    "C": "Canadian and World Studies",
    "E": "English",
    "F": "French",
    "G": "Guidance and Career Education",
    "H": "Social Sciences and Humanities",
    "I": "Computer Studies",
    "K": "Alternative Education",
    "L": "Classical and International Languages",
    "M": "Mathematics",
    "N": "First Nations, Métis and Inuit Studies",
    "P": "Health and Physical Education",
    "S": "Science",
    "T": "Technological Education",
}


def subject_for(code):
    if code.startswith(("IDC", "IDP")):
        return "Interdisciplinary Studies"
    return SUBJECTS.get(code[0], "Other")


def read_ministry_courses(path):
    raw = path.read_bytes()
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    try:
        data = raw.decode(encoding)
    except UnicodeDecodeError:
        data = raw.decode("cp1252")

    fields = {
        "code": {"code", "coursecode", "ministrycoursecode"},
        "name": {
            "name", "coursename", "coursetitle", "coursedescription",
            "coursetitledescription", "description",
        },
        "grade": {"grade", "coursegrade", "gradelevel"},
    }
    for delimiter in ("\t", ",", "|", ";"):
        rows = csv.reader(io.StringIO(data), delimiter=delimiter)
        for row in rows:
            header = [re.sub(r"[^a-z]", "", cell.lower()) for cell in row]
            columns = {
                field: next((i for i, cell in enumerate(header) if cell in aliases), None)
                for field, aliases in fields.items()
            }
            if None not in columns.values():
                break
        else:
            continue

        courses = {}
        last_column = max(columns.values())
        pathway_column = next(
            (i for i, cell in enumerate(header) if cell in {"pathway", "pathwaysordestination"}),
            None,
        )
        for row in rows:
            if len(row) <= last_column:
                continue
            code, name, grade = (row[columns[field]].strip() for field in fields)
            code = code.upper()
            level = re.fullmatch(r"Level\s+(\d+)", grade, re.IGNORECASE)
            grade = re.fullmatch(r"(?:Grade\s+)?(9|10|11|12)", grade, re.IGNORECASE)
            if not name or not re.fullmatch(r"[A-Z]{3}[A-Z0-9]{2,3}", code):
                continue
            if grade:
                courses[code] = {"grade": int(grade[1]), "name": name}
            elif level:
                courses[code] = {"grade": None, "level": int(level[1]), "name": name}
            if code in courses and pathway_column is not None and pathway_column < len(row):
                courses[code]["pathway"] = row[pathway_column].strip()
        if courses:
            return courses
    raise ValueError(
        f"No Grades 9–12 courses found in {path.name}. Check the code, name, and grade columns."
    )


def load_courses():
    path = DATA / "ontario_courses.txt"
    courses = read_ministry_courses(path) if path.is_file() else {}
    sourced = json.loads((DATA / "course_rules.json").read_text(encoding="utf-8"))
    for code, course in sourced.items():
        courses[code] = {**course, **courses.get(code, {})}
    return dict(sorted(
        courses.items(),
        key=lambda item: (item[1]["grade"] or 13, item[1].get("level", 0), item[0]),
    ))


COURSES = load_courses()
