"""Smoke test the VoiceOS tools against a running Flask planner.

Run Flask first (python3 -m flask --app backend.app run --port 5001), then:
    .venv/bin/python test_voice.py
"""

import voice_server as voice


def main():
    found = voice.find_courses("MCR3U")
    assert "MCR3U" in found, found

    plan = voice.plan_courses(10, ["MTH1W", "SNC1W", "ENL1W"], "engineering")
    assert "on track" in plan, plan

    skip = voice.what_if("skip", "functions")
    assert "blocked" in skip, skip
    assert voice.STUDENT["skipped"] == ["MCR3U"], voice.STUDENT

    back = voice.what_if("add", "functions")
    assert "still open" in back, back

    built = voice.build_roadmap()
    assert "on the screen" in built, built
    assert voice.STUDENT["skipped"] == [], voice.STUDENT

    done = voice.mark_course_completed("MPM2D")
    assert "MPM2D" in voice.STUDENT["completed"], voice.STUDENT

    for message in (found, plan, skip, back, built, done):
        print(message, "\n")
    print("All voice tools work.")


if __name__ == "__main__":
    main()
