"""Safe loading of project-local environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENV_PATH = PROJECT_ROOT / ".env"


def load_project_env(env_path=None):
    """Load .env without overriding existing process environment variables."""
    path = Path(env_path).expanduser().resolve() if env_path else DEFAULT_ENV_PATH

    if not path.is_file():
        return False

    load_dotenv(dotenv_path=path, override=False)
    return True
