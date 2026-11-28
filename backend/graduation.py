"""Estimate Ontario diploma progress from confirmed courses and a reachable plan."""

from datetime import date

from .catalogue import COURSES
from .roadmap import build_roadmap

SOURCE = (
    "https://www.ontario.ca/document/ontario-schools-kindergarten-grade-12-policy-and-"
    "program-requirements/diploma-and-certificate-requirements-related-procedures"
)

# Standard and locally developed courses that may be on older transcripts.
OLDER_COURSES = {
    "ENG1D": 9, "ENG1P": 9, "ENG1L": 9, "ENG2L": 10,
    "FRA1D": 9, "FRA1P": 9, "FRA1L": 9, "FRA2L": 10,
    "MPM1D": 9, "MFM1P": 9, "MAT1L": 9, "MAT2L": 10,
    "SNC1D": 9, "SNC1P": 9, "SNC1L": 9, "SNC2L": 10,
    "CGC1P": 9, "CHC2L": 10, "FSF1P": 9,
}
COURSE_GRADES = {**OLDER_COURSES, **{code: course["grade"] for code, course in COURSES.items()}}
SECONDARY_GRADES = {9, 10, 11, 12}


def credit_rules(modern, french, second_language_group):
    first_language = "French" if french else "English"
    second_language = "English" if french else "French as a second language"
    core = ("FRA", "FRL") if french else ("ENG", "ENL")
    support = ("FFA", "FFP") if french else ("ESL", "ELD")
    second = ("EAE", "EAN") if french else ("FSF", "FEF", "FIF")
    literacy = "CCL" if french else "OLC"
    codes = set(COURSE_GRADES)

    def subject(prefixes, grades=None):
        return {
            code for code in codes
            if code.startswith(prefixes) and (grades is None or COURSE_GRADES[code] in grades)
            and not code.endswith("S")  # Transition courses do not fill a full-credit slot.
        }

    def requirement(key, label, options, credits=1):
        return (key, label, credits, options)

    rules = []
    for grade in range(9, 13):
        options = subject(core, {grade})
        if grade <= 11:
            options |= subject(support)
        if grade >= 11:
            options |= subject(literacy)
        if grade == 11:
            options |= subject("NBF" if french else "NBE", {11})
        rules.append(requirement(f"language_{grade}", f"Grade {grade} {first_language}", options))

    math = subject("M", SECONDARY_GRADES)
    science = subject("S", SECONDARY_GRADES)
    arts = subject("A", SECONDARY_GRADES) | {"NAC1O"}
    physical_education = subject("P", SECONDARY_GRADES)
    technology = subject("T", SECONDARY_GRADES)
    second_language_codes = subject(second)
    co_op = {"DCO3O"}

    rules.extend([
        requirement("math_3", "Grade 11 or 12 mathematics", subject("M", {11, 12})),
        requirement("math_1", "Grade 9 mathematics" if modern else "Mathematics credit 1",
                    subject("M", {9}) if modern else math),
        requirement("math_2", "Grade 10 mathematics" if modern else "Mathematics credit 2",
                    subject("M", {10}) if modern else math),
    ])
    rules.extend([
        requirement("science_1", "Science", science),
        requirement("science_2", "Science", science),
        requirement("geography", "Grade 9 Canadian geography", subject("CGC", {9})),
        requirement("history", "Grade 10 Canadian history", subject("CHC", {10})),
        requirement("arts", "Arts", arts),
        requirement("physical_education", "Health and physical education", physical_education),
        requirement("second_language", second_language, second_language_codes),
        requirement("civics", "Civics and citizenship", {"CHV2O"}, 0.5),
        requirement("careers", "Career studies", {"GLC2O"}, 0.5),
    ])
    if modern:
        rules.extend([
            requirement("technology", "Grade 9 or 10 technological education", subject("T", {9, 10})),
            requirement(
                "stem", "Additional STEM-related credit",
                math | science | technology | subject(("B", "IC")) | co_op,
            ),
        ])
    else:
        language_electives = (
            subject("F", SECONDARY_GRADES) - subject(("FSF", "FEF", "FIF"))
            if french else subject("E", SECONDARY_GRADES) - subject("EA")
        )
        group_options = (
            (subject(("H", "C", "G", "L")) - {"CHV2O", "GLC2O", "CCL3O", "CCL4O"})
            | language_electives | subject(core) | subject(literacy),
            arts | physical_education | subject("B"),
            subject("S", {11, 12}) | technology | subject("IC"),
        )
        for number, options in enumerate(group_options, start=1):
            options = options | co_op
            if number in (1, second_language_group):
                options |= second_language_codes
            rules.append(requirement(f"group_{number}", f"Group {number} credit", options))
    return rules


def assign_credits(rules, completed, projected):
    """Use each credit once, prioritizing earned credits over projected credits."""
    assignments = {}

    def assign(code, visited):
        candidates = [key for key, _, _, options in rules if code in options]
        for key in sorted(candidates, key=assignments.__contains__):
            if key in visited:
                continue
            visited.add(key)
            if key not in assignments or assign(assignments[key], visited):
                assignments[key] = code
                return True
        return False

    for code in sorted(completed) + sorted(projected - completed):
        assign(code, set())

    return [
        {
            "id": key,
            "label": label,
            "credits": credits,
            "status": (
                "earned" if assignments.get(key) in completed
                else "planned" if key in assignments
                else "missing"
            ),
            "course_codes": [assignments[key]] if key in assignments else [],
        }
        for key, label, credits, _ in rules
    ]


def read_requirements(profile):
    year = profile.get("grade9_start_year")
    if type(year) is not int or not 2020 <= year <= date.today().year:
        raise ValueError("grade9_start_year must be the starting calendar year, from 2020 onward.")

    language = profile.get("school_language", "english")
    if language not in ("english", "french"):
        raise ValueError("school_language must be english or french.")

    def number(field, allow_half=False):
        value = profile.get(field)
        if value is None:
            return None
        if type(value) is int and value >= 0:
            return value
        if allow_half and type(value) is float and value >= 0 and value % 0.5 == 0:
            return value
        unit = "a nonnegative number in half-credit steps" if allow_half else "a nonnegative integer"
        raise ValueError(f"{field} must be {unit}.")

    def flag(field):
        value = profile.get(field)
        if value is not None and type(value) is not bool:
            raise ValueError(f"{field} must be true or false.")
        return value

    return {
        "year": year,
        "language": language,
        "optional_credits": number("optional_credits_earned", allow_half=True),
        "community_hours": number("community_involvement_hours"),
        "online_credits": number("online_learning_credits", allow_half=True),
        "online_opted_out": flag("online_learning_opted_out"),
        "literacy_met": flag("literacy_met"),
        "financial_literacy_met": flag("financial_literacy_met"),
        "financial_literacy_exempt": flag("financial_literacy_exempt"),
    }


def checklist_item(key, label, earned, required, exempt=False):
    return {
        "id": key,
        "label": label,
        "earned": earned,
        "required": required,
        "remaining": 0 if exempt else None if earned is None else max(0, required - earned),
        "status": (
            "exempt" if exempt else "needs_confirmation" if earned is None
            else "met" if earned >= required else "missing"
        ),
    }


def graduation_checklist(grade, completed, in_progress, planned, requirements):
    # Include earlier-grade courses the student needs to make up.
    first_grade = min([grade, *(COURSE_GRADES.get(code) or grade for code in planned | in_progress)])
    roadmap = build_roadmap(first_grade, completed, planned, in_progress=in_progress)
    reachable = {
        row["code"] for row in roadmap if row["code"] in planned | in_progress
        and row["status"] in {"eligible", "available_if_planned", "in_progress"}
    }

    year = requirements["year"]
    french = requirements["language"] == "french"
    modern = year >= 2024
    options = [
        assign_credits(credit_rules(modern, french, group), completed, reachable)
        for group in ((2,) if modern else (2, 3))
    ]

    def credit_total(rows, status):
        return sum(row["credits"] for row in rows if row["status"] == status)

    compulsory = max(options, key=lambda rows: (
        credit_total(rows, "earned"), credit_total(rows, "planned"),
    ))
    literacy_codes = {"CCL3O", "CCL4O"} if french else {"OLC3O", "OLC4O"}
    literacy = requirements["literacy_met"]
    if literacy is None and completed & literacy_codes:
        literacy = True
    other = [
        checklist_item("optional_credits", "Optional credits", requirements["optional_credits"], 13 if modern else 12),
        checklist_item("community_involvement", "Community involvement hours", requirements["community_hours"], 40),
        checklist_item("literacy", "Provincial literacy requirement", literacy, True),
        checklist_item("online_learning", "Online learning credits", requirements["online_credits"], 2,
                       exempt=requirements["online_opted_out"]),
    ]
    if year >= 2025:
        other.append(checklist_item("financial_literacy", "Financial literacy in Grade 10 Career Studies",
                                    requirements["financial_literacy_met"], True,
                                    exempt=requirements["financial_literacy_exempt"]))
    return {
        "grade9_start_year": year,
        "school_language": requirements["language"],
        "source": SOURCE,
        "total_credits_required": 30,
        "compulsory_credits_required": 17 if modern else 18,
        "compulsory_credits_earned": credit_total(compulsory, "earned"),
        "compulsory_credits_planned": credit_total(compulsory, "planned"),
        "compulsory_credits_missing": credit_total(compulsory, "missing"),
        "compulsory_requirements": compulsory,
        "other_requirements": other,
        "course_codes_to_review": sorted(
            (completed - COURSE_GRADES.keys()) | ((planned | in_progress) - reachable - completed)
        ),
        "notes": [
            "Use the school transcript for optional credits and school-approved exceptions.",
            "Ask guidance to verify substitutions, transfer credits, locally recorded co-op credits, "
            "and special-case credits against the transcript.",
        ],
    }
