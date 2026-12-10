"""Project-wide paths and settings for the backend.

Everything that depends on where a file lives, or on an environment
variable, is defined here, so no other module builds paths by hand and
the backend works no matter which folder it is started from.

Folder layout this module assumes::

    <project>/
        backend/          <- BACKEND_DIR (this package lives in backend/app)
            data/
            logs/
            .env
        frontend/
            public/car-images/   <- CAR_IMAGES_DIR
"""

import os
import pathlib

import dotenv

BACKEND_DIR = pathlib.Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

# Read backend/.env once, whatever the current working directory is.
dotenv.load_dotenv(BACKEND_DIR / ".env")

# --- Datasets -------------------------------------------------------------
DATA_DIR = BACKEND_DIR / "data"
RAW_CARS_CSV = DATA_DIR / "raw" / "egypt_cars_dataset.csv"
CLEAN_CARS_CSV = DATA_DIR / "processed" / "cars_clean.csv"
IMAGE_MAP_CSV = DATA_DIR / "images" / "car_id_image_map.csv"

# The car photos are served by the frontend (Vite's public/ folder). The
# backend only checks that a file exists before it advertises its path.
CAR_IMAGES_DIR = PROJECT_DIR / "frontend" / "public" / "car-images"
CAR_IMAGES_URL_PREFIX = "/car-images"

# --- Logging --------------------------------------------------------------
LOG_DIR = BACKEND_DIR / "logs"
EVENT_LOG_FILE = LOG_DIR / "api_events.jsonl"

# --- Gemini ---------------------------------------------------------------
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# --- Web server -----------------------------------------------------------
# Browser origins that may call the API (the Vite dev server by default).
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def get_gemini_api_key() -> str:
    """Returns the Gemini API key from the environment.

    Returns:
        The value of GEMINI_API_KEY.

    Raises:
        ValueError: If the variable is missing or empty.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not found in backend/.env")
    return api_key
