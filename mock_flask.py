"""Small standalone planner for exercising the VoiceOS integration."""

from flask import Flask, request

app = Flask(__name__)
CATALOGUE = [
    {"grade": 11, "code": "ICS3U", "name": "Introduction to Computer Science"},
    {"grade": 12, "code": "ICS4U", "name": "Computer Science"},
]


@app.get("/api/courses")
def courses():
    return {"courses": CATALOGUE}


@app.post("/api/plan")
def plan():
    profile = request.get_json()
    completed = profile["completed"]

    def status(planned):
        if "ICS3U" in completed:
            return "eligible"
        if "ICS3U" in planned:
            return "available_if_planned"
        return "blocked"

    before = status(profile.get("previous_planned", []))
    after = status(profile.get("planned", []))
    roadmap = [
        {
            **course,
            "status": "eligible" if course["code"] == "ICS3U" else after,
            "requires": [] if course["code"] == "ICS3U" else ["ICS3U"],
            "prerequisite_options": [] if course["code"] == "ICS3U" else [["ICS3U"]],
        }
        for course in CATALOGUE
        if course["code"] not in completed and course["grade"] >= profile["grade"]
    ]
    impact = [
        {**row, "previous_status": before}
        for row in roadmap
        if row["code"] == "ICS4U" and before != after
    ]
    return {"roadmap": roadmap, "impact": impact}


if __name__ == "__main__":
    app.run(port=5000)
