"""Render a joke as a dynamic multi-panel rage comic strip using Rich."""

from __future__ import annotations

import shutil
import textwrap
from typing import Optional

from rich.panel import Panel
from rich.layout import Layout
from rich.console import Console
from rich import box

from meme.characters import get_character, assign_character


def _build_standard_panels(
    joke: dict, character: str
) -> list[dict]:
    """Build a 2-panel layout for a single chosen character (manual override)."""
    setup = joke.get("setup") or ""
    delivery = joke.get("delivery")
    text = joke.get("text", "")

    if delivery:
        return [
            {"character": character, "speech": setup},
            {"character": character, "speech": delivery},
        ]
    return [
        {"character": character, "speech": text},
    ]


def _split_text_at_boundary(text: str) -> tuple[str, str]:
    """Split a single text into two parts at a natural boundary."""
    import re
    for sep in ("?", "!", ".", ", but", ", and", ", so", " and ", " but "):
        idx = text.find(sep)
        if idx != -1 and idx < len(text) - 2:
            split_at = idx + len(sep)
            first = text[:split_at].strip()
            second = text[split_at:].strip()
            if first and second and len(first) > 3 and len(second) > 3:
                return first, second
    return text, ""


def _build_fallback_panels(joke: dict) -> list[dict]:
    """Build panels using keyword-based character assignment (no LLM).

    For 2-part jokes, assigns separate characters to setup and delivery.
    For single-text jokes, tries to split at a natural boundary to make 2 panels.
    """
    from meme.characters import RAGE_CHARACTERS

    setup = joke.get("setup") or ""
    delivery = joke.get("delivery")
    text = joke.get("text", "")

    if delivery:
        setup_char = assign_character(setup, joke.get("category"))
        delivery_char = assign_character(delivery, joke.get("category"))
        if setup_char == delivery_char:
            keys = list(RAGE_CHARACTERS.keys())
            idx = keys.index(delivery_char) if delivery_char in keys else 0
            delivery_char = keys[(idx + 1) % len(keys)]
        return [
            {"character": setup_char, "speech": setup},
            {"character": delivery_char, "speech": delivery},
        ]

    # Try to split single-text into 2 panels at a natural boundary
    part1, part2 = _split_text_at_boundary(text)
    if part2:
        char1 = assign_character(part1, joke.get("category"))
        char2 = assign_character(part2, joke.get("category"))
        if char1 == char2:
            keys = list(RAGE_CHARACTERS.keys())
            idx = keys.index(char2) if char2 in keys else 0
            char2 = keys[(idx + 1) % len(keys)]
        return [
            {"character": char1, "speech": part1},
            {"character": char2, "speech": part2},
        ]

    char = assign_character(text, joke.get("category"))
    return [
        {"character": char, "speech": text},
    ]


def render_panels(
    joke: dict, panels: list[dict], color: bool = True
) -> str:
    """Render a comic strip with *N* dynamic panels."""
    panel_width = min(shutil.get_terminal_size().columns, 140)

    def wrap_text(text: str) -> str:
        return textwrap.fill(text, width=panel_width - 4)

    rows: list[Layout] = []
    for entry in panels:
        char = get_character(entry["character"])
        char_color = char.get("color", "white")
        char_name = char.get("name", entry["character"])
        char_art = char.get("art", "")

        speech_text = entry.get("speech") or ""
        speech_bubble = Panel(
            wrap_text(speech_text) if speech_text else "",
            box=box.ROUNDED,
            title=char_name,
            title_align="left",
        )
        char_display = Panel(
            char_art,
            title=char_name,
            border_style=char_color,
        )

        row = Layout()
        row.split_row(
            Layout(name="speech", ratio=1),
            Layout(name="art", ratio=1),
        )
        row["speech"].update(speech_bubble)
        row["art"].update(char_display)
        rows.append(row)

    layout = Layout()
    if not rows:
        return ""

    if len(rows) == 1:
        layout.update(rows[0])
    else:
        layout.split_column(
            *(Layout(row, ratio=1) for row in rows)
        )

    console = Console(
        force_terminal=True,
        width=panel_width,
        no_color=not color,
    )
    with console.capture() as capture:
        console.print(layout)

    return capture.get()


def render_comic(
    joke: dict, character: str = "troll_face", color: bool = True
) -> str:
    """Render a joke with a specific character (backward compatible)."""
    panels = _build_standard_panels(joke, character)
    return render_panels(joke, panels, color)


def build_comic_strip(
    joke: dict, character: Optional[str] = None, color: bool = True
) -> str:
    """Build a rendered comic strip.

    When *character* is given, uses that character for all panels.
    Otherwise tries the local LLM; falls back to keyword-based assignment.
    """
    if character is not None:
        panels = _build_standard_panels(joke, character)
        return render_panels(joke, panels, color)

    try:
        from meme.llm import select_panels as llm_select

        llm_panels = llm_select(joke)
        if llm_panels:
            panel_dicts = [
                {"character": p.character, "speech": p.speech}
                for p in llm_panels
            ]
            return render_panels(joke, panel_dicts, color)
    except ImportError:
        pass

    panels = _build_fallback_panels(joke)
    return render_panels(joke, panels, color)
