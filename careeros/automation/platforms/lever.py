from .base import BasePlatform


class LeverPlatform(BasePlatform):
    name = "lever"
    friendly_name = "Lever"

    URL_HINTS = ["lever.co", "jobs.lever.co", "app.lever.co"]
    HTML_HINTS = ["lever", "application-form", "postings"]

    SUBMIT_SELECTORS = [
        "button[type=submit]",
        "button:has-text('Submit Application')",
        "button:has-text('Apply')",
        "input[type=submit]",
    ]
    RESUME_INPUT_HINTS = ["resume", "cv"]
    COVER_LETTER_INPUT_HINTS = ["cover", "letter"]
