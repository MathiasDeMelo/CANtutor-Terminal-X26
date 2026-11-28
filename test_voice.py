# test_voice.py
"""Smoke test the VoiceOS tools against a running Flask planner."""

import voice_server as voice


def main():
    catalogue = voice.find_courses("ICS3U")
    assert "ICS3U" in catalogue, catalogue

    initial = voice.plan_courses(10, [], "ICS4U")
    assert "blocked on this plan" in initial, initial

    added = voice.what_if("add", "ICS3U", apply_change=True)
    assert "available if you complete ICS3U" in added, added

    preview = voice.what_if("skip", "ICS3U")
    assert "blocked on this plan" in preview, preview
    assert voice.STUDENT["planned"] == ["ICS3U"], voice.STUDENT

    skipped = voice.what_if("skip", "ICS3U", apply_change=True)
    assert "blocked on this plan" in skipped, skipped
    assert voice.STUDENT["planned"] == [], voice.STUDENT

    completed = voice.mark_course_completed("ICS3U")
    assert "as completed" in completed, completed
    assert voice.STUDENT["completed"] == ["ICS3U"], voice.STUDENT

    for message in (initial, added, preview, skipped, completed):
        print(message)


if __name__ == "__main__":
    main()
