"""Fetch jokes from JokeAPI with fallback chain and session dedup."""

from __future__ import annotations

import hashlib
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request

TOPIC_MAP = {
    "programmer": "Programming",
    "software engineer": "Programming",
    "dev": "Programming",
    "coding": "Programming",
    "programming": "Programming",
    "dad": None,
    "pun": "Pun",
    "dark": "Dark",
    "random": "Any",
    "general": "Any",
}

CACHE_DIR = os.path.expanduser("~/.meme/cache")
CACHE_FILE = os.path.join(CACHE_DIR, "jokes.json")
CACHE_TTL = 3600
SEEN_LOG = os.path.join(CACHE_DIR, "seen.log")
SEEN_LOG_MAX = 1000
BATCH_SIZE = 5
MAX_RETRIES = 5

_seen_this_session: set[str] = set()


def _ensure_cache_dir():
    os.makedirs(CACHE_DIR, exist_ok=True)


def _joke_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_seen_log() -> set[str]:
    try:
        with open(SEEN_LOG, "r") as f:
            raw = f.read().strip()
            if raw:
                return set(json.loads(raw))
    except (FileNotFoundError, json.JSONDecodeError, ValueError):
        pass
    return set()


def _append_to_seen_log(text: str):
    h = _joke_hash(text)
    seen = _load_seen_log()
    seen.add(h)
    sorted_seen = sorted(seen)
    if len(sorted_seen) > SEEN_LOG_MAX:
        sorted_seen = sorted_seen[-SEEN_LOG_MAX:]
    _ensure_cache_dir()
    with open(SEEN_LOG, "w") as f:
        json.dump(sorted_seen, f)


def _is_persistently_seen(text: str) -> bool:
    h = _joke_hash(text)
    return h in _load_seen_log()


def _is_seen(joke: dict) -> bool:
    text = joke.get("text", "")
    if not text:
        return False
    if text in _seen_this_session:
        return True
    return _is_persistently_seen(text)


def _mark_seen(joke: dict):
    text = joke.get("text", "")
    if text:
        _seen_this_session.add(text)
        _append_to_seen_log(text)



def _read_cache():
    try:
        with open(CACHE_FILE, "r") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

    if not isinstance(data, dict):
        return None
    if time.time() - data.get("cached_at", 0) > CACHE_TTL:
        return None

    jokes = data.get("jokes", [])
    for j in jokes:
        if isinstance(j, dict) and "text" in j:
            j.setdefault("seen_count", 0)
    return [j for j in jokes if isinstance(j, dict) and "text" in j] or None


def _write_cache(jokes):
    _ensure_cache_dir()

    existing = {"jokes": [], "cached_at": time.time()}
    try:
        with open(CACHE_FILE, "r") as f:
            existing = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    by_text: dict[str, dict] = {}
    for j in existing.get("jokes", []):
        t = j.get("text")
        if t:
            j.setdefault("seen_count", 0)
            by_text[t] = j

    for j in jokes:
        t = j.get("text")
        if t:
            j.setdefault("seen_count", 0)
            if t in by_text:
                j["seen_count"] = by_text[t]["seen_count"]
            by_text[t] = j

    existing["jokes"] = list(by_text.values())
    existing["cached_at"] = time.time()

    with open(CACHE_FILE, "w") as f:
        json.dump(existing, f, indent=1)


def _increment_seen(joke: dict):
    text = joke.get("text", "")
    if not text:
        return
    cache = _read_cache()
    if cache is None:
        return
    for j in cache:
        if j.get("text") == text:
            j["seen_count"] = j.get("seen_count", 0) + 1
            break
    _write_cache(cache)
    joke["seen_count"] = joke.get("seen_count", 0) + 1


def _parse_jokeapi_item(data: dict, category: str) -> dict:
    result = {
        "category": data.get("category", category),
        "source": "jokeapi",
        "seen_count": 0,
    }
    if data.get("type") == "twopart":
        setup = data.get("setup", "")
        delivery = data.get("delivery", "")
        result["setup"] = setup
        result["delivery"] = delivery
        result["text"] = "{} {}".format(setup, delivery)
    else:
        result["setup"] = None
        result["delivery"] = None
        result["text"] = data.get("joke", "")
    return result


def _batch_fetch_jokeapi(category: str) -> list[dict]:
    if category is None:
        return []
    url = "https://v2.jokeapi.dev/joke/{}?safe-mode&amount={}".format(
        category, BATCH_SIZE
    )
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("error", False):
            return []
        jokes_raw = data.get("jokes", [data])
        return [
            _parse_jokeapi_item(item, category)
            for item in jokes_raw
            if isinstance(item, dict) and not item.get("error")
        ]
    except (urllib.error.URLError, urllib.error.HTTPError,
            json.JSONDecodeError, OSError, ValueError):
        return []


def _fetch_official_joke(category: str) -> dict | None:
    try:
        if category and category.lower() in ("programming", "general"):
            url = f"https://official-joke-api.appspot.com/jokes/{category.lower()}/random"
        else:
            url = "https://official-joke-api.appspot.com/jokes/random"
            
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            
        if isinstance(data, list) and len(data) > 0:
            item = data[0]
        elif isinstance(data, dict):
            item = data
        else:
            return None
            
        return {
            "source": "official_joke_api",
            "category": item.get("type", category),
            "setup": item.get("setup"),
            "delivery": item.get("punchline"),
            "text": f"{item.get('setup', '')} {item.get('punchline', '')}",
            "seen_count": 0
        }
    except Exception:
        return None


def _fetch_groandeck(topic: str) -> dict | None:
    try:
        url = "https://groandeck.com/api/v1/random"
        if topic and topic.lower() != "random":
            url += f"?category={urllib.parse.quote(topic)}"
            
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            
        if not data.get("setup"):
            return None
            
        return {
            "source": "groandeck",
            "category": data.get("tags", [topic])[0] if data.get("tags") else topic,
            "setup": data.get("setup"),
            "delivery": data.get("punchline"),
            "text": f"{data.get('setup', '')} {data.get('punchline', '')}",
            "seen_count": 0
        }
    except Exception:
        return None


def _fetch_icanhaz(topic: str):
    from urllib.parse import quote
    try:
        topic_lower = topic.lower() if topic else ""
        if topic and topic_lower not in ("dad", "random", "general"):
            url = "https://icanhazdadjoke.com/search?term={}&limit=1".format(
                quote(topic)
            )
        else:
            url = "https://icanhazdadjoke.com/"
        req = urllib.request.Request(url)
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("status") != 200:
            return None
        results = data.get("results")
        if results is not None:
            if not results:
                return None
            joke_data = results[0]
        else:
            joke_data = data
        joke_text = joke_data.get("joke", "")
        if not joke_text:
            return None
        return {
            "text": joke_text,
            "setup": None,
            "delivery": None,
            "source": "icanhaz",
            "category": topic or "dad",
            "seen_count": 0,
        }
    except (urllib.error.URLError, urllib.error.HTTPError,
            json.JSONDecodeError, OSError, ValueError):
        return None


def _pick_best_joke(jokes: list[dict]) -> dict | None:
    if not jokes:
        return None
    min_seen = min(j.get("seen_count", 0) for j in jokes)
    candidates = [j for j in jokes if j.get("seen_count", 0) == min_seen]
    return random.choice(candidates).copy()


def _from_cache(category: str, topic: str, ignore_seen: bool = False) -> dict | None:
    jokes = _read_cache()
    if not jokes:
        return None

    if category:
        matching = [
            j for j in jokes
            if j.get("category", "").lower() == category.lower()
        ]
    elif topic:
        tl = topic.lower()
        matching = [
            j for j in jokes
            if j.get("category", "").lower() == tl
            or j.get("source") == "icanhaz"
            or tl in (j.get("text") or "").lower()
        ]
    else:
        matching = []

    if not matching:
        matching = jokes

    if not ignore_seen:
        unseen = [j for j in matching if not _is_seen(j)]
        if unseen:
            return _pick_best_joke(unseen)

    return _pick_best_joke(matching)


def _from_fallback(topic: str) -> dict:
    from meme.fallback import FALLBACK_JOKES

    matching = [
        j for j in FALLBACK_JOKES
        if j.get("category", "").lower() == (topic or "").lower()
    ]
    if not matching:
        matching = FALLBACK_JOKES

    joke = random.choice(matching).copy()
    joke["source"] = "fallback"
    joke["category"] = joke.get("category", topic)
    joke.setdefault("seen_count", 0)
    for key in ("setup", "delivery"):
        if key not in joke:
            joke[key] = None
    return joke


def fetch_joke(topic=None) -> dict | None:
    if topic is None:
        topic = "random"

    topic_lower = topic.lower() if isinstance(topic, str) else topic
    category = TOPIC_MAP.get(topic_lower, topic)

    for _ in range(MAX_RETRIES):
        joke = None

        if joke is None:
            from meme.llm import generate_joke
            llm_joke = generate_joke(topic or category)
            if llm_joke and not _is_seen(llm_joke):
                joke = llm_joke
                _write_cache([joke])

        if joke is None and category is not None:
            cache_jokes = _read_cache()
            if cache_jokes:
                cat_matches = [
                    j for j in cache_jokes
                    if j.get("category", "").lower() == category.lower()
                    and not _is_seen(j)
                ]
                if cat_matches:
                    joke = _pick_best_joke(cat_matches)

        if joke is None:
            gd_joke = _fetch_groandeck(topic)
            if gd_joke:
                _write_cache([gd_joke])
                if not _is_seen(gd_joke):
                    joke = gd_joke

        if joke is None and category is not None:
            fresh = _batch_fetch_jokeapi(category)
            if fresh:
                unseen = [j for j in fresh if not _is_seen(j)]
                if unseen:
                    _write_cache(unseen)
                    joke = _pick_best_joke(unseen)
                else:
                    _write_cache(fresh)

        if joke is None:
            off_joke = _fetch_official_joke(category)
            if off_joke:
                _write_cache([off_joke])
                if not _is_seen(off_joke):
                    joke = off_joke

        if joke is None:
            joke = _fetch_icanhaz(topic)
            if joke:
                _write_cache([joke])
                if _is_seen(joke):
                    joke = None

        if joke is None:
            joke = _from_cache(category, topic, ignore_seen=True)

        if joke is None:
            joke = _from_fallback(topic)

        if joke is None:
            return None

        _mark_seen(joke)
        _increment_seen(joke)
        return joke

    joke = _from_cache(category, topic, ignore_seen=True)
    if joke:
        return joke
    return _from_fallback(topic)


def list_topics():
    return sorted(TOPIC_MAP.keys())


def mark_joke_seen(joke: dict):
    _mark_seen(joke)
    _increment_seen(joke)
