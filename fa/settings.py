"""Settings overlay that serves the generated Persian templates and static files."""

import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent / "English_web_application"
sys.path.insert(0, str(PROJECT_DIR))

from English_web_application.settings import *  # noqa: E402,F403

FA_DIR = Path(__file__).resolve().parent
TEMPLATES = [
    {**TEMPLATES[0], "DIRS": [
        str(FA_DIR / app / "templates")
        for app in ("Account", "Home", "Dashboard", "Lesson", "Translator", "Vocabulary")
    ]},
    *TEMPLATES[1:],
]
STATICFILES_DIRS = [FA_DIR / "static", *STATICFILES_DIRS]
