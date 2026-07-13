from .base import BasePlatform


class GreenhousePlatform(BasePlatform):
    name = "greenhouse"
    friendly_name = "Greenhouse"

    URL_HINTS = ["greenhouse.io", "boards.greenhouse.io", "job-boards.greenhouse.io"]
    HTML_HINTS = ["data-section", "application_form", "greenhouse"]

    SUBMIT_SELECTORS = [
        "button[type=submit]",
        "button:has-text('Submit Application')",
        "button:has-text('Apply')",
        "input[type=submit]",
    ]
    RESUME_INPUT_HINTS = ["resume", "cv"]
    COVER_LETTER_INPUT_HINTS = ["cover", "letter"]
