"""Configuration and cache directory management."""

import os
from pathlib import Path
from typing import Optional

CONFIG_DIR = Path.home() / ".meme"
CACHE_DIR = CONFIG_DIR / "cache"
CACHE_FILE = CACHE_DIR / "jokes.json"
CACHE_TTL = 3600  # 1 hour in seconds

# Topic-to-JokeAPI category mapping
TOPIC_MAP: dict[str, Optional[str]] = {
    "programmer": "Programming",
    "software engineer": "Programming",
    "dev": "Programming",
    "coding": "Programming",
    "programming": "Programming",
    "dad": None,  # falls back to icanhazdadjoke
    "pun": "Pun",
    "dark": "Dark",
    "spooky": "Spooky",
    "christmas": "Christmas",
    "misc": "Misc",
    "random": "Any",
    "general": "Any",
}

# Fallback search terms for icanhazdadjoke
FALLBACK_SEARCH: dict[str, str] = {
    "dad": "dad",
    "science": "science",
    "food": "food",
    "animal": "animal",
    "history": "history",
    "music": "music",
    "movie": "movie",
    "sport": "sport",
}


def ensure_dirs() -> None:
    """Create config and cache directories."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)


def resolve_topic(topic: Optional[str]) -> Optional[str]:
    """Resolve a user-provided topic to a JokeAPI category."""
    if topic is None:
        return None
    tl = topic.lower().strip()
    return TOPIC_MAP.get(tl, tl)  # pass through unknown topics as-is


def get_cache_age() -> Optional[float]:
    """Get age of cache file in seconds, or None if missing."""
    if not CACHE_FILE.exists():
        return None
    return os.path.getmtime(CACHE_FILE)
