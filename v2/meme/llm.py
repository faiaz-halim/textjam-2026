"""LLM integration for dynamic comic panel selection via OpenCode Zen.

Connects to the OpenCode Zen API to understand joke structure, split it into panels,
choose appropriate rage comic characters, and generate conversation-style bubbles.

When Zen is unavailable (e.g. no API key), consumers fall back to the keyword-based
:func:`meme.characters.assign_character`.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

ZEN_BASE_URL = "https://opencode.ai/zen/v1"
ZEN_MODEL = "deepseek-v4-flash-free"

PANEL_SPLIT_PROMPT = """Analyze the joke and create a 3-4 panel rage comic strip.

Rules:
1. Understand the joke and break it into 3-4 comic panels with a natural flow.
2. Each panel must use a DIFFERENT character from: troll_face, rage_guy, forever_alone, me_gusta, fuuuu, y_u_no, poker_face, not_bad, mad_face, derp, okay_guy, cereal_guy, oh_god_why.
3. Write natural, humorous speech for each panel that builds the joke progressively:
   - First panel: character sets up or introduces the topic
   - Middle panels: character reacts, questions, or builds anticipation
   - Final panel: character delivers the punchline or reacts to it
4. Speech text should feel like a conversation between different characters reacting to the joke.
5. NEVER repeat the same character in consecutive panels.
6. NEVER explain the joke. ONLY output valid JSON.

Output ONLY valid JSON:
[{"character": "troll_face", "speech": "setup text"},
 {"character": "y_u_no", "speech": "reaction or question"},
 {"character": "derp", "speech": "escalation text"},
 {"character": "forever_alone", "speech": "punchline or reaction"}]

Example:

Joke: What's red and bad for your teeth? A brick.
Output: [{"character": "troll_face", "speech": "Hey, I've got a riddle for you."},
         {"character": "y_u_no", "speech": "What's red and bad for your teeth?"},
         {"character": "derp", "speech": "A brick! Hahaha!"},
         {"character": "rage_guy", "speech": "THAT DOESN'T EVEN MAKE SENSE!"}]

Joke: Why did the programmer quit his job? Because he didn't get arrays.
Output: [{"character": "troll_face", "speech": "Why did the programmer quit his job?"},
         {"character": "y_u_no", "speech": "I dunno, why?"},
         {"character": "forever_alone", "speech": "Because he didn't get arrays."},
         {"character": "rage_guy", "speech": "BOOOOO! That was terrible!"}]
"""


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
        return f"{setup} {delivery}"
    return text


def _is_llm_configured() -> bool:
    import os
    return bool(os.environ.get("OPENCODE_ZEN_KEY"))


JOKE_GENERATION_PROMPT = """Generate a brand new, highly original, and genuinely funny joke.
Do not use classic or overused internet jokes. Be creative.
Topic/Category constraints: {topic}

Return ONLY valid JSON in this exact format:
{{"setup": "The first part of the joke...", "delivery": "The punchline..."}}
"""

def _response_text(msg: object) -> str:
    """Extract text from a chat completion message, handling reasoning models.

    DeepSeek reasoning models put chain-of-thought in ``reasoning_content``
    and the final answer in ``content``.  If ``content`` is empty, fall back
    to ``reasoning_content`` so we still get output when the model runs out of
    token budget mid-reasoning.
    """
    content: str = getattr(msg, "content", "") or ""
    if content.strip():
        return content
    reasoning: str = getattr(msg, "reasoning_content", None) or ""
    return reasoning


def _extract_json_from_text(text: str) -> Optional[str]:
    """Extract the first JSON object ``{...}`` from *text*.

    Handles cases where a reasoning model wraps the JSON in prose or markdown.
    """
    import re

    if "```" in text:
        for block in text.split("```"):
            block = block.strip()
            if block.startswith("json"):
                block = block.removeprefix("json").strip()
            if block.startswith("{"):
                return block

    m = re.search(r"\{[^{}]*\"setup\"[^{}]*\}", text, re.DOTALL)
    if m:
        return m.group()

    m = re.search(r"\{[^{}]*\}", text, re.DOTALL)
    if m:
        return m.group()

    return None


def generate_joke(topic: str) -> Optional[dict]:
    """Generate a fresh joke using the LLM if configured."""
    if not _is_llm_configured():
        return None

    try:
        from openai import OpenAI
        import os
        from rich.console import Console

        client = OpenAI(
            base_url=ZEN_BASE_URL,
            api_key=os.environ.get("OPENCODE_ZEN_KEY")
        )

        console = Console(stderr=True)
        system_prompt = JOKE_GENERATION_PROMPT.format(topic=topic or "Any topic, make it funny")

        with console.status("Generating fresh joke via AI...", spinner="dots"):
            response = client.chat.completions.create(
                model=ZEN_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": "Generate a joke now."},
                ],
                temperature=0.9,
                max_tokens=1024,
            )
        raw = _response_text(response.choices[0].message).strip()

        if not raw:
            logger.warning("LLM returned empty response")
            return None

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            extracted = _extract_json_from_text(raw)
            if extracted:
                try:
                    data = json.loads(extracted)
                except json.JSONDecodeError:
                    data = None
            else:
                data = None

        if data and "setup" in data and "delivery" in data:
            return {
                "source": "llm",
                "category": topic or "ai",
                "setup": data["setup"],
                "delivery": data["delivery"],
                "text": f"{data['setup']} {data['delivery']}",
                "seen_count": 0
            }
    except Exception as e:
        logger.warning("LLM joke generation failed: %s", e)
    return None

def _call_llm(joke_text: str) -> Optional[str]:
    """Send the joke to the LLM and return the raw response text.

    Returns ``None`` when the server is unreachable or an error occurs.
    """
    if not _is_llm_configured():
        logger.info("OPENCODE_ZEN_KEY not set — skipping LLM panel selection")
        return None

    try:
        from openai import OpenAI
        import os
        from rich.console import Console

        client = OpenAI(
            base_url=ZEN_BASE_URL,
            api_key=os.environ.get("OPENCODE_ZEN_KEY")
        )

        console = Console(stderr=True)
        user_prompt = f"Joke:\n{joke_text}\n\nOutput:"
        with console.status("Analyzing joke structure...", spinner="dots"):
            response = client.chat.completions.create(
                model=ZEN_MODEL,
                messages=[
                    {"role": "system", "content": PANEL_SPLIT_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.7,
                max_tokens=1024,
            )
        return _response_text(response.choices[0].message).strip()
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


def _extract_panels(parsed: list) -> list[JokePanel]:
    panels: list[JokePanel] = []
    for item in parsed[:4]:
        if not isinstance(item, dict):
            continue
        speech = item.get("speech") or item.get("speech_text")
        char = item.get("character", "derp")
        if speech is not None:
            if not isinstance(speech, str):
                speech = str(speech)
            speech = speech.strip().strip("\"'")
            if len(speech) > 1:
                panels.append(JokePanel(character=char, speech=speech))
    return panels


def _split_text_at_boundary(text: str) -> tuple[str, str]:
    """Split a single text into two parts at a natural boundary."""
    for sep in ("?", "!", ".", ", but", ", and", ", so"):
        idx = text.find(sep)
        if idx != -1 and idx < len(text) - 2:
            split_at = idx + len(sep)
            first = text[:split_at].strip()
            second = text[split_at:].strip()
            if first and second and len(first) > 3 and len(second) > 3:
                return first, second
    return text, ""


def select_panels(joke: dict) -> Optional[list[JokePanel]]:
    topic = joke.get("topic") or joke.get("category")
    joke_text = _build_joke_text(joke)
    
    if not joke_text:
        return None

    raw = _call_llm(joke_text)
    if raw:
        parsed = _parse_json_array(raw)
        if parsed:
            panels = _extract_panels(parsed)
            if len(panels) >= 2:
                logger.info(
                    "LLM produced %d panels with assigned characters", len(panels)
                )
                return panels

    # Fallback: split text at natural boundary for 2 panels
    from meme.characters import assign_character
    part1, part2 = _split_text_at_boundary(joke_text)
    if part2:
        from meme.characters import RAGE_CHARACTERS
        char1 = assign_character(part1, topic)
        char2 = assign_character(part2, topic)
        if char1 == char2:
            keys = list(RAGE_CHARACTERS.keys())
            idx = keys.index(char2) if char2 in keys else 0
            char2 = keys[(idx + 1) % len(keys)]
        return [
            JokePanel(character=char1, speech=part1),
            JokePanel(character=char2, speech=part2),
        ]

    char = assign_character(joke_text, topic)
    return [JokePanel(character=char, speech=joke_text)]
