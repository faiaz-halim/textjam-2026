# meme — Rage comics ASCII jokes in your terminal

Fetches jokes from the internet and renders them as multi-panel rage comic strips with ASCII art characters directly in your terminal.

```
╭─ ... ─────────────────────────────────────╮╭────── Troll Face ───────╮
│ Knock knock. Who's there? Recursion.      ││                         │
│ Recursion who? Knock knock.               ││ ░░░░▄▄▄▄▀▀▀▀▀▀▀▀▄▄▄▄▄▄  │
│                                           ││ ░░░░█░░░░▒▒▒▒▒▒▒▒▒▒▒▒░░ │
╰───────────────────────────────────────────╯╰─────────────────────────╯
╭─ Rage Guy ────────────────────────────────╮╭─────── Rage Guy ────────╮
│ Knock knock. Who's there? Recursion.      ││                         │
│ Recursion who? Knock knock.               ││     ▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄   │
│                                           ││ ▄▄▄▄▄▄▄▄               │
╰───────────────────────────────────────────╯╰─────────────────────────╯
```

## Requirements

- Python 3.9+

## Install

```bash
cd v2
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Run

```bash
# Show a random joke as a rage comic strip
meme

# Filter by topic
meme --topic programmer
meme -t dad

# Choose a specific reaction character
meme -t pun -c me_gusta

# No color (plain ASCII)
meme --no-color

# List available topics
meme --list-topics

# List available characters
meme --list-characters

# All options at once
meme -t programming -c troll_face --no-color

# Run without installing (from the v2/ directory)
python -m meme -t science
```

## Usage

```
 Usage: meme [OPTIONS]

 Rage comics ASCII jokes in your terminal

╭─ Options ─────────────────────────────────────────────╮
│ --topic      -t      TEXT  Filter jokes by topic      │
│ --character  -c      TEXT  Rage comic character       │
│ --list-topics        -l    List available topics      │
│ --list-characters          List available characters  │
│ --no-color                 Disable ANSI color output  │
│ --help                     Show this message          │
╰────────────────────────────────────────────────────────╯
```

## Topics

| Topic | API source | Category |
|-------|-----------|----------|
| `programmer` | JokeAPI | Programming |
| `dad` | icanhazdadjoke | Dad jokes |
| `pun` | JokeAPI | Pun |
| `dark` | JokeAPI | Dark |
| `general` | JokeAPI | Any |
| `random` | JokeAPI | Any |
| `science`, `food`, `animal`, ... | icanhazdadjoke | Topic search |

Unknown topics fall back to search. If all APIs fail, 10 bundled offline jokes are used.

## Characters

| Name | Color | Style |
|------|-------|-------|
| `troll_face` | Green | Classic troll |
| `rage_guy` | Red | Furious rage |
| `forever_alone` | Blue | Depressed loner |
| `me_gusta` | Yellow | Creepy/smug |
| `fuuuu` | Red | Extreme rage/frustration |
| `y_u_no` | Cyan | Confused/questioning |
| `poker_face` | White | Neutral/unimpressed |
| `not_bad` | Bright yellow | Smug approval |
| `mad_face` | Bright red | Extreme anger |
| `derp` | Magenta | Silly/goofy |

Characters auto-assign based on joke sentiment. Override with `--character`.

## Joke fallback chain

```
JokeAPI (v2.jokeapi.dev)  →  icanhazdadjoke  →  disk cache (~/.meme/cache/)  →  10 bundled fallback jokes
```

Cache lives at `~/.meme/cache/jokes.json` with a 1-hour TTL.

## Project structure

```
meme/
├── __init__.py      # Package metadata
├── __main__.py      # python -m meme support
├── cli.py           # Typer CLI entry point
├── config.py        # Cache dirs, topic mapping
├── characters.py    # 10 rage faces + ANSI colors
├── comic.py         # Rich multipanel comic renderer
├── jokes.py         # Joke fetching + fallback chain
└── fallback.py      # 10 bundled offline jokes
```

## Credits

Built with [Rich](https://github.com/Textualize/rich) for terminal rendering,
[Typer](https://github.com/fastapi/typer) for CLI, and
[JokeAPI](https://v2.jokeapi.dev/) + [icanhazdadjoke](https://icanhazdadjoke.com/) for jokes.
