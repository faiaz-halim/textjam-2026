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

| Topic | Category |
|-------|----------|
| `programmer` | Programming |
| `dad` | Dad jokes |
| `pun` | Pun |
| `dark` | Dark |
| `general` | Any |
| `random` | Any |
| `science`, `food`, `animal`, ... | Topic search |

Topics route to all available APIs in the fallback chain (see below). Unknown topics search across all sources.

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

Jokes are fetched in priority order (retries up to 5 times):

| Priority | Source | Description |
|----------|--------|-------------|
| 1 | **LLM** (OpenCode Zen) | Generates a fresh joke via `deepseek-v4-flash-free` when `OPENCODE_ZEN_KEY` is set |
| 2 | **Disk cache** | Previously fetched jokes matching the topic (unseen only) |
| 3 | **Groandeck** ([groandeck.com](https://groandeck.com)) | Crowd-sourced jokes with setup/punchline format |
| 4 | **JokeAPI** ([v2.jokeapi.dev](https://v2.jokeapi.dev/)) | Categorized joke database (Programming, Dark, Pun, Any) |
| 5 | **Official Joke API** ([official-joke-api.appspot.com](https://official-joke-api.appspot.com/)) | Simple setup/punchline joke API |
| 6 | **icanhazdadjoke** ([icanhazdadjoke.com](https://icanhazdadjoke.com/)) | Dad joke database |
| 7 | **Disk cache** (all) | Any cached joke, even if previously seen |
| 8 | **Bundled fallback** | 10 offline jokes bundled in `fallback.py` |

Cache lives at `~/.meme/cache/jokes.json` with a 1-hour TTL.

### Panel generation

Jokes are also processed by the LLM (if configured) to split into 3-4 comic panels with unique character assignments per panel. Falls back to keyword-based sentiment analysis (`meme/characters.py`) when Zen is unavailable.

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
[OpenCode Zen](https://opencode.ai/docs/zen/) (DeepSeek V4 Flash Free) for LLM features.

Joke sources: [JokeAPI](https://v2.jokeapi.dev/),
[icanhazdadjoke](https://icanhazdadjoke.com/),
[Official Joke API](https://official-joke-api.appspot.com/),
and [Groandeck](https://groandeck.com/).
