"""CLI entry point for the meme application."""

import typer
from typing import Optional

from meme.config import ensure_dirs
from meme.jokes import fetch_joke, list_topics
from meme.comic import build_comic_strip
from meme.characters import list_characters

app = typer.Typer(
    name="meme",
    help="Rage comics ASCII jokes in your terminal",
    no_args_is_help=True,
)


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    topic: Optional[str] = typer.Option(
        None, "--topic", "-t",
        help="Filter jokes by topic (e.g., 'software engineer')",
    ),
    character: Optional[str] = typer.Option(
        None, "--character", "-c",
        help="Rage comic character for the reaction panel",
    ),
    show_topics: bool = typer.Option(
        False, "--list-topics", "-l",
        help="List available joke topics",
    ),
    show_chars: bool = typer.Option(
        False, "--list-characters",
        help="List available rage characters",
    ),
    no_color: bool = typer.Option(
        False, "--no-color",
        help="Disable ANSI color output",
    ),
):
    """Show a random joke as a rage comic ASCII strip."""
    ensure_dirs()

    if show_topics:
        typer.echo("Available topics:")
        for t in list_topics():
            typer.echo(f"  \u2022 {t}")
        raise typer.Exit()

    if show_chars:
        typer.echo("Available characters:")
        for c in list_characters():
            typer.echo(f"  \u2022 {c}")
        raise typer.Exit()

    joke = fetch_joke(topic)
    strip = build_comic_strip(joke, character=character, color=not no_color)
    print(strip)
