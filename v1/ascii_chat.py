#!/usr/bin/env python3
"""
ascii_chat.py — Terminal chat that generates ASCII art from your prompts.
Uses DeepSeek V4 Flash (free) via OpenCode Zen API.
"""

import subprocess
import shutil
import sys
import os
import re
import tempfile

MODEL = "opencode/deepseek-v4-flash-free"
OPENCODE_BIN = os.path.expanduser("~/.opencode/bin/opencode")


def strip_ansi(text):
    return re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', text)


def clean_output(raw):
    text = raw.replace('\r\n', '\n').replace('\r', '\n')
    text = strip_ansi(text)
    lines = text.split('\n')
    cleaned = []
    for line in lines:
        s = line.strip()
        if not s or 'Sisyphus' in s or s == '^D':
            continue
        cleaned.append(line.rstrip())
    return '\n'.join(cleaned).strip()


import os
import json
import urllib.request
import urllib.error

# Load .env file manually to avoid external dependencies
if os.path.exists('.env'):
    with open('.env', 'r') as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith('#') and '=' in _line:
                _k, _v = _line.split('=', 1)
                os.environ[_k.strip()] = _v.strip().strip("'").strip('"')

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")

def run_llm(prompt_text):
    prompt_msgs = [{"role": "user", "content": prompt_text}]
    
    try:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json"
        }
        data = json.dumps({
            "model": "google/gemma-4-31b-it:free",
            "messages": prompt_msgs
        }).encode("utf-8")
        
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['choices'][0]['message']['content'].strip()
    except Exception as e:
        print(f"\n[OpenRouter failed: {e}. Falling back to LM Studio...]\n")
    
    try:
        url = "http://localhost:1234/v1/chat/completions"
        headers = {
            "Content-Type": "application/json"
        }
        data = json.dumps({
            "model": "google/gemma-4-12b",
            "messages": prompt_msgs
        }).encode("utf-8")
        
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['choices'][0]['message']['content'].strip()
    except Exception as e:
        print(f"\n[LM Studio failed: {e}.]\n")
        return None



# ─── Face templates ──────────────────────────────────────────────────────────

FACE_GLASSES = r"""
    .--============--.
  //============-=====\\
 //     |        |     \\
||  (O-O)       (O-O)   ||
||   ...         ...    ||
||   --|    |    |--    ||
||     |    |    |      ||
 \\   / \  / \  / \    //
  \\_/   \/   \/   \__//
    \   --______--   /
     \ /   ____  \ /
      \   /    \  /
      _\  \____/ /_
    _/ |________| \_
   /   |________|   \
  |    |________|    |
  |____|________|____|
  |||| |||||||| ||||||
  |||| |||||||| ||||||"""

FACE_GLASSES_SMILE = r"""
    .--============--.
  //============-=====\\
 //     |        |     \\
||  (O-O)       (O-O)   ||
||   ...         ...    ||
||   --|  \  /  |--    ||
||     |   \/   |      ||
 \\   / \      / \    //
  \\_/   \    /   \__//
    \     \__/       /
     \   / ____\    /
      \  / /  \ \_/
      _\/  \__/  /_
    _/ |________| \_
   /   |________|   \
  |    |________|    |
  |____|________|____|
  |||| |||||||| ||||||
  |||| |||||||| ||||||"""

FACE_PLAIN = r"""
       .--=======--.
     //======-======\\
    //   |     |     \\
   ||  (|)     (|)    |
   ||   '       '     |
   ||   --|   |--     |
   ||     |   |       |
    \\   / \ / \     //
     \\_/   \/   \__//
      \    __      /
       \  /  \   _/
       _\/ __ \_/_
     _/ |_/  \_| \_
    /   |______|   \
   |    |______|    |
   |____|______|____|
   |||| |||||| ||||
   |||| |||||| ||||"""

FACE_WOMAN = r"""
      .--===========--.
    //====--=====--====\\
   //    |         |    \\
  || (O) |   (O)   | (O) ||
  ||  '  |    '    |  '  ||
  ||  --_|  \ /   _|--  ||
  ||    _|   V    |_     ||
   \\  / \_     _/ \    //
    \\/    \___/    \__//
     \    /     \    /
      \  /  ___  \  /
      _\/  /   \  \/_
    _/ |__|     |__| \_
   /   |___________|   \
  |    |___________|    |
  |____|___________|____|
  ||||  |||||||  ||||||
  ||||  |||||||  ||||||"""

FACES = {
    "glasses": FACE_GLASSES,
    "glasses_smile": FACE_GLASSES_SMILE,
    "plain": FACE_PLAIN,
    "woman": FACE_WOMAN,
}

CAT = [
'      /\\_/\\',
'     ( o.o )',
'      > ^ <',
'     /     \\',
'    /       \\',
'   /         \\',
'  /    ___    \\',
' /    /   \\    \\',
'/____/     \\____\\',
]

TREE = [
'         @@@',
'        @@@@@',
'       @@@@@@@',
'      @@@@@@@@@',
'     @@@@@@@@@@@',
'    @@@@@@@@@@@@@',
'   @@@@@@@@@@@@@@@',
'  @@@@@@@@@@@@@@@@@',
' @@@@@@@@@@@@@@@@@@@',
'        |||||',
'        |||||',
'        |||||',
'       /|||||\\',
'      //|||||\\\\',
'     ///|||||\\\\\\',
'        |||||',
'        |||||',
'     ___|||||___',
'    /    |||    \\',
'   /     |||     \\',
'  /______|||______\\',
]

HOUSE = [
'        /\\',
'       /  \\',
'      /    \\',
'     /______\\',
'     |  []  |',
'     |      |',
'     |  __  |',
'     | |  | |',
'     |_|__|_|',
'    /   ||   \\',
'   /    ||    \\',
'  /_____||_____\\',
'  |  __  ||  __ |',
'  | |  | || |  ||',
'  |_|__|_||_|__||',
]

SCENES = {
    "tree": "\n".join(TREE),
    "cat": "\n".join(CAT),
    "house": "\n".join(HOUSE),
}


def generate_ascii(prompt):
    pl = prompt.lower()

    face_kw = ['man', 'woman', 'boy', 'girl', 'person', 'guy', 'face',
               'portrait', 'head', 'glasses', 'spectacles', 'hair',
               'beard', 'mustache', 'bald', 'smiling', 'child']
    if any(k in pl for k in face_kw):
        has_glasses = 'glasses' in pl or 'spectacles' in pl or 'round' in pl
        has_smile = 'smil' in pl or 'happy' in pl
        is_woman = 'woman' in pl or 'girl' in pl or 'lady' in pl or 'female' in pl
        if is_woman:
            return FACES["woman"]
        elif has_glasses and has_smile:
            return FACES["glasses_smile"]
        elif has_glasses:
            return FACES["glasses"]
        else:
            return FACES["plain"]

    for key, kws in {"tree": ['tree', 'forest', 'plant'],
                     "cat": ['cat', 'kitten', 'kitty'],
                     "house": ['house', 'home', 'building']}.items():
        if any(k in pl for k in kws):
            return SCENES[key]

    art = run_llm(
        "ASCII art of: " + prompt + "\n"
        "Use @%#*+=-:. characters (@=dark to .=light). "
        "~35 chars wide. Return ONLY the art."
    )
    return art if art else "Could not generate ASCII art."


def main():
    tw = shutil.get_terminal_size().columns
    print("=" * tw)
    print("  ASCII Art Generator")
    print(f"  Model: {MODEL}")
    print("  Type 'exit' or 'quit' to stop")
    print("=" * tw)
    print()

    while True:
        try:
            p = input("Describe: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not p:
            continue
        if p.lower() in ('exit', 'quit'):
            break
        print()
        print(generate_ascii(p))
        print()
        print("-" * tw)
        print()

    print("Bye!")


if __name__ == "__main__":
    main()
