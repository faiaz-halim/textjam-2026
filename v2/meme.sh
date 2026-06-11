#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

# Load OpenRouter API key from ~/.meme/.env if not already set
if [ -z "$OPENROUTER_API_KEY" ] && [ -f "$HOME/.meme/.env" ]; then
    source "$HOME/.meme/.env"
fi

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

if ! .venv/bin/pip show meme > /dev/null 2>&1; then
    echo "Installing meme package and dependencies..."
    .venv/bin/pip install -e .
fi

.venv/bin/meme "$@"
