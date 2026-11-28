"""Check completed courses against verified prerequisite rules."""


def meets_prerequisites(required, completed):
    return required == [] or any(
        all(code in completed for code in option) for option in (required or [])
    )
