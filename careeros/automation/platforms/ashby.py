from .base import BasePlatform


class AshbyPlatform(BasePlatform):
    name = "ashby"
    friendly_name = "Ashby"

    URL_HINTS = ["ashbyhq.com", "jobs.ashbyhq.com", "api.ashbyhq.com"]
    HTML_HINTS = ["ashby", "apply-form", "ashby-application"]

    SUBMIT_SELECTORS = [
        "button[type=submit]",
        "button:has-text('Submit Application')",
        "button:has-text('Submit')",
        "input[type=submit]",
    ]
    RESUME_INPUT_HINTS = ["resume", "cv"]
    COVER_LETTER_INPUT_HINTS = ["cover", "letter"]
