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


def _normalize_art(art: str, target_w: int, target_h: int) -> str:
    """Pad or crop ASCII art to uniform dimensions, centered both axes."""
    lines = [l.strip() for l in art.strip("\n").split("\n")]

    # --- height ---
    if len(lines) > target_h:
        diff = len(lines) - target_h
        top_crop = diff // 2
        lines = lines[top_crop : top_crop + target_h]
    else:
        diff = target_h - len(lines)
        top_pad = diff // 2
        bottom_pad = diff - top_pad
        lines = [""] * top_pad + lines + [""] * bottom_pad

    # --- width ---
    result: list[str] = []
    for line in lines:
        if len(line) > target_w:
            diff = len(line) - target_w
            left_crop = diff // 2
            result.append(line[left_crop : left_crop + target_w])
        else:
            diff = target_w - len(line)
            left_pad = diff // 2
            right_pad = diff - left_pad
            result.append(" " * left_pad + line + " " * right_pad)

    return "\n".join(result)


def render_panels(
    joke: dict, panels: list[dict], color: bool = True
) -> str:
    """Render a comic strip with *N* dynamic panels.

    All character art is normalised to uniform size so that every
    panel (row) occupies the same screen area.
    """
    terminal_width = shutil.get_terminal_size().columns
    panel_width = min(terminal_width, 140)

    # --- collect arts & measure natural dimensions ---
    arts: list[str] = []
    max_w = 0
    max_h = 0
    for entry in panels:
        char = get_character(entry["character"])
        art = char.get("art", "")
        lines = art.strip("\n").split("\n")
        stripped = [l.strip() for l in lines]
        h = len(stripped)
        w = max((len(l) for l in stripped), default=0)
        max_w = max(max_w, w)
        max_h = max(max_h, h)
        arts.append("\n".join(stripped))

    # Normalise all art to the widest panel's width, capped at ~45% of terminal
    # so both columns stay balanced.
    art_content_w = min(max_w, int(panel_width * 0.45))
    art_content_w = max(art_content_w, 30)    # at least 30
    def _wrap(text: str, w: int) -> str:
        return textwrap.fill(text, width=w) if text else ""

    rows: list[Layout] = []
    for i, entry in enumerate(panels):
        char = get_character(entry["character"])
        char_color = char.get("color", "white")
        char_name = char.get("name", entry["character"])

        normalised = _normalize_art(arts[i], art_content_w, max_h)

        speech_text = entry.get("speech") or ""
        speech_bubble = Panel(
            _wrap(speech_text, art_content_w),
            box=box.ROUNDED,
            title=char_name,
            title_align="left",
        )
        char_display = Panel(
            normalised,
            title=char_name,
            border_style=char_color,
            padding=0,
        )

        row = Layout()
        row.split_row(
            Layout(name="speech", ratio=1),
            Layout(name="art", ratio=1),
        )
        row["speech"].update(speech_bubble)
        row["art"].update(char_display)
        rows.append(row)

    if not rows:
        return ""

    row_h = max_h + 4
    console = Console(
        force_terminal=True,
        width=panel_width,
        height=row_h,
        no_color=not color,
    )

    output_parts: list[str] = []
    for row in rows:
        with console.capture() as capture:
            console.print(row)
        output_parts.append(capture.get().rstrip("\n"))

    return "\n".join(output_parts)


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
