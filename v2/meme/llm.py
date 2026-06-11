"""LLM integration for dynamic comic panel selection via omlx.

Connects to a locally-running omlx OpenAI-compatible server to analyze
joke structure and split it into panels. Character assignment is done
by keyword analysis for reliability.

When omlx is unavailable, consumers fall back to the keyword-based
:func:`meme.characters.assign_character`.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

OMLX_BASE_URL = "http://127.0.0.1:8000/v1"
OMLX_MODEL = "Qwen2.5-1.5B"

# Prompt focused purely on text splitting — character assignment is
# handled by keyword analysis for reliability.
PANEL_SPLIT_PROMPT = """Split the joke into 2 parts for a 2-panel comic strip.

Part 1 = the setup or first sentence. Part 2 = the punchline or rest of the joke.

Rules:
- Copy speech text VERBATIM from the joke. Do NOT rephrase, summarize, or add reactions.
- If the joke has SETUP and PUNCHLINE labels, use those.
- If it's a single sentence, split into first half and second half at a natural boundary (comma, "but", "and", or after the first clause).
- If it can't be split, repeat the full text in both parts.

Output ONLY valid JSON:
[{"part": "setup", "speech": "exact text"}, {"part": "punchline", "speech": "exact text"}]

Examples:

Joke: SETUP: Why did the programmer quit his job?
PUNCHLINE: Because he didn't get arrays.
Output: [{"part": "setup", "speech": "Why did the programmer quit his job?"}, {"part": "punchline", "speech": "Because he didn't get arrays."}]

Joke: I told my wife she was drawing her eyebrows too high. She looked surprised.
Output: [{"part": "setup", "speech": "I told my wife she was drawing her eyebrows too high."}, {"part": "punchline", "speech": "She looked surprised."}]

Joke: What's orange and sounds like a parrot? A carrot.
Output: [{"part": "setup", "speech": "What's orange and sounds like a parrot?"}, {"part": "punchline", "speech": "A carrot."}]

No other text. No markdown. No explanation."""


@dataclass
class JokePanel:
    """A single panel in the comic strip.

    Attributes:
        character: The character key (e.g. ``"troll_face"``).
        speech: Text shown in the speech bubble, or ``None`` for a reaction-only panel.
    """

    character: str
    speech: Optional[str] = None


def _build_joke_text(joke: dict) -> str:
    """Concatenate joke fields into a single descriptive text."""
    setup = joke.get("setup")
    delivery = joke.get("delivery")
    text = joke.get("text", "")

    if setup and delivery:
        return f"SETUP: {setup}\nPUNCHLINE: {delivery}"
    return text


def _is_omlx_available() -> bool:
    """Return ``True`` if the omlx server responds on the health endpoint."""
    import urllib.request

    base = OMLX_BASE_URL.replace("/v1", "")
    try:
        req = urllib.request.Request(base + "/health")
        with urllib.request.urlopen(req, timeout=2):
            return True
    except Exception:
        return False


def _list_omlx_models() -> list[str]:
    """Return list of model IDs served by omlx."""
    try:
        from openai import OpenAI

        client = OpenAI(base_url=OMLX_BASE_URL, api_key="not-needed")
        models = client.models.list()
        return [m.id for m in models]
    except Exception:
        return []


def _call_llm(joke_text: str) -> Optional[str]:
    """Send the joke to the LLM and return the raw response text.

    Returns ``None`` when the server is unreachable or an error occurs.
    """
    if not _is_omlx_available():
        logger.info("omlx not available — skipping LLM panel selection")
        return None

    available = _list_omlx_models()
    if OMLX_MODEL not in available:
        logger.info(
            "Expected model %r not found in omlx models (%s) — skipping LLM",
            OMLX_MODEL,
            ", ".join(available) if available else "none",
        )
        return None

    try:
        from openai import OpenAI
        from rich.console import Console

        client = OpenAI(base_url=OMLX_BASE_URL, api_key="not-needed")

        console = Console(stderr=True)
        user_prompt = f"Joke:\n{joke_text}\n\nOutput:"
        with console.status("Analyzing joke structure...", spinner="dots"):
            response = client.chat.completions.create(
                model=OMLX_MODEL,
                messages=[
                    {"role": "system", "content": PANEL_SPLIT_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=512,
            )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning("LLM call failed: %s", e)
        return None


def _parse_json_array(text: str) -> Optional[list]:
    """Parse a JSON array from *text*, handling markdown fences and trailing content."""
    text = text.strip()

    # Strip markdown code fences
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("[") or part.startswith("json"):
                candidate = part.removeprefix("json").strip()
                if candidate.startswith("["):
                    text = candidate
                    break

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find a JSON array via regex
    import re

    match = re.search(r"\[[\s\S]*\]", text)
    if match:
        candidate = match.group()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    return None


def _extract_speeches(parsed: list) -> list[str]:
    """Extract speech text strings from a parsed LLM response.

    Handles both the new split format (``{"part": ..., "speech": ...}``)
    and the old format (``{"character": ..., "speech": ...}``).
    """
    speeches: list[str] = []
    for item in parsed[:3]:
        if not isinstance(item, dict):
            continue
        speech = item.get("speech") or item.get("speech_text")
        if speech is not None:
            if not isinstance(speech, str):
                speech = str(speech)
            speech = speech.strip().strip("\"'")
            if len(speech) > 1:
                speeches.append(speech)
    return speeches


def _assign_characters(
    speeches: list[str], topic: Optional[str] = None
) -> list[JokePanel]:
    """Assign characters to speech texts using keyword analysis.

    Deduplicates characters if the same one is assigned to consecutive panels.
    """
    from meme.characters import assign_character

    if not speeches:
        return []

    panels: list[JokePanel] = []
    for speech in speeches:
        char = assign_character(speech, topic)
        panels.append(JokePanel(character=char, speech=speech))

    # Deduplicate: if two adjacent panels have the same character, shift one
    if len(panels) >= 2 and panels[0].character == panels[1].character:
        from meme.characters import RAGE_CHARACTERS

        keys = list(RAGE_CHARACTERS.keys())
        idx = keys.index(panels[1].character) if panels[1].character in keys else 0
        panels[1].character = keys[(idx + 1) % len(keys)]

    return panels


def select_panels(joke: dict) -> Optional[list[JokePanel]]:
    """Select comic panels for *joke*.

    For two-part jokes (setup + delivery), uses the existing structure
    directly and assigns characters via keyword analysis.

    For single-text jokes, asks the local LLM to split the text into
    two natural parts, then assigns characters via keyword analysis.

    Returns a list of :class:`JokePanel` instances, or ``None`` if no
    splitting is possible.
    """
    topic = joke.get("topic") or joke.get("category")

    # For 2-part jokes, use existing structure — no LLM needed
    setup = joke.get("setup")
    delivery = joke.get("delivery")
    if setup and delivery:
        speeches: list[str] = [setup, delivery]
        return _assign_characters(speeches, topic)

    # Single-text joke — try LLM to split naturally
    joke_text = _build_joke_text(joke)
    if not joke_text:
        return None

    raw = _call_llm(joke_text)
    if raw:
        parsed = _parse_json_array(raw)
        if parsed:
            speeches = _extract_speeches(parsed)
            if len(speeches) >= 2:
                logger.info(
                    "LLM split single-text joke into %d parts", len(speeches)
                )
                return _assign_characters(speeches, topic)

    # LLM unavailable or failed — single panel with keyword character
    from meme.characters import assign_character

    char = assign_character(joke_text, topic)
    return [JokePanel(character=char, speech=joke_text)]
