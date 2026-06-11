#!/usr/bin/env python3
"""
ascii_chat.py — Terminal chat that generates ASCII art from your prompts.
Uses OpenRouter API (qwen/qwen3-coder:free) to write Python code
that renders the art, then LM Studio (lfm2.5-vl-1.6b) verifies output.
"""

import shutil
import os
import re
import subprocess
import json
import urllib.request
import tempfile
from collections import Counter

GENERATOR_MODEL = "opencode/deepseek-v4-flash-free"
VERIFIER_MODEL = "lfm2.5-vl-1.6b"
LMSTUDIO_URL = "http://localhost:1234/v1/chat/completions"
MAX_ATTEMPTS = 6

CODE_PROMPT = (
    "Write a detailed Python script that prints beautiful ASCII art of {subject}. "
    "Use only print() statements with hardcoded string literals — no loops, no imports. "
    "Make the art 45-55 characters wide and 20-30 lines tall with proper proportions. "
    "Use a variety of characters for shading and outlines: @ % # * + = - . : O o M W w / \\ | _ ( ) [ ] {{ }}. "
    "Draw recognizable outlines with distinctive features (eyes, nose, mouth, hair, limbs, etc). "
    "Make it look like real detailed ASCII art, not a simple sketch. "
    "Output ONLY the Python code wrapped in a ```python block."
)


def extract_python_code(raw):
    """Extract Python code from ```python block, or ``` block as fallback."""
    if not raw:
        return None
    blocks = re.findall(r'```python\s*\n(.*?)```', raw, re.DOTALL)
    if blocks:
        return blocks[-1].strip()
    blocks = re.findall(r'```\s*\n(.*?)```', raw, re.DOTALL)
    if blocks:
        return blocks[-1].strip()
    return None


def run_python_code(code):
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            tmp_path = f.name
        result = subprocess.run(
            ['python3', tmp_path],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip() or None
    except subprocess.TimeoutExpired:
        return None
    except Exception:
        return None
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def call_zen_binary(prompt_text, model=GENERATOR_MODEL):
    try:
        env = {**os.environ, "HOME": "/home/faiaz"}
        result = subprocess.run(
            ["/home/faiaz/.opencode/bin/opencode", "run", prompt_text,
             "--model", "opencode/deepseek-v4-flash-free"],
            capture_output=True, text=True, timeout=120,
            env=env
        )
        raw = re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', result.stdout + result.stderr)
        lines = raw.splitlines()
        lines = [l for l in lines if not l.strip().startswith(('> Sisyphus', '$ ', '```'))]
        return '\n'.join(lines).strip()
    except Exception as e:
        print(f"\n[Zen binary failed: {e}]\n")
        return None


def call_lmstudio(prompt_text, model, max_tokens=2048, temperature=0.7):
    try:
        headers = {"Content-Type": "application/json"}
        data = json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt_text}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }).encode("utf-8")
        req = urllib.request.Request(LMSTUDIO_URL, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=300) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            msg = result["choices"][0]["message"]
            content = (msg.get("content") or "").strip()
            reasoning = (msg.get("reasoning_content") or "").strip()
            combined = (content + "\n" + reasoning).strip()
            return combined or None
    except Exception as e:
        print(f"\n[LM Studio ({model}) failed: {e}]\n")
        return None


def verify_art(art, prompt):
    check_text = (
        f"You are an ASCII art judge. Does this ASCII art depict \"{prompt}\"?\n\n"
        f"{art}\n\n"
        "Answer with only YES or NO."
    )
    result = call_lmstudio(check_text, model=VERIFIER_MODEL, max_tokens=64, temperature=0.2)
    return result is not None and "YES" in result.upper()


def is_blob(art):
    """Detect if ASCII art is a generic blob rather than a recognizable subject."""
    if not art:
        return True
    lines = [l.rstrip() for l in art.splitlines() if l.strip()]
    if len(lines) < 3:
        return True

    chars = [c for c in art if c not in (' ', '\n', '\t')]
    if not chars:
        return True

    unique_chars = set(chars)
    if len(unique_chars) < 3:
        return True

    char_counts = Counter(chars)
    most_common_char, most_common_count = char_counts.most_common(1)[0]
    if (most_common_count / len(chars)) > 0.60 and most_common_char in ('%', '#', '@', '*', '='):
        return True

    detail_lines = 0
    for line in lines:
        s = line.strip()
        if len(s) < 2:
            continue
        line_chars = set(c for c in s if c != ' ')
        if len(line_chars) >= 3:
            detail_lines += 1
            continue
        for i in range(1, len(s) - 1):
            if s[i] == ' ' and s[i - 1] != ' ' and s[i + 1] != ' ':
                detail_lines += 1
                break

    if detail_lines / max(len(lines), 1) < 0.3:
        return True

    return False


def generate_ascii(prompt):
    code = None
    art = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        if attempt == 1:
            prompt_text = CODE_PROMPT.format(subject=prompt)
        else:
            prev_art_preview = art[:300] if art else "(none)"
            prompt_text = (
                f"The previous Python code didn't produce recognizable ASCII art of \"{prompt}\".\n"
                f"Write improved detailed Python code that creates beautiful ASCII art of {prompt}.\n"
                f"Use more characters, better outlines, and distinctive features.\n"
                f"Only use print() statements. No imports.\n"
                f"Make it 45-55 characters wide and 20-30 lines tall.\n"
                f"Output ONLY the Python code in a ```python block.\n\n"
                f"Previous code:\n{code}\n\n"
                f"Output of previous code:\n{prev_art_preview}"
            )

        raw = call_zen_binary(prompt_text)
        new_code = extract_python_code(raw)
        if not new_code:
            print(f"\n[Attempt {attempt}/{MAX_ATTEMPTS}: no valid code extracted, retrying...]\n")
            continue
        code = new_code

        art = run_python_code(code)
        if not art:
            print(f"\n[Attempt {attempt}/{MAX_ATTEMPTS}: code error, retrying...]\n")
            continue

        if is_blob(art):
            print(f"\n[Attempt {attempt}/{MAX_ATTEMPTS}: blob detected, retrying...]\n")
            continue

        if verify_art(art, prompt):
            break

        print(f"\n[Attempt {attempt}/{MAX_ATTEMPTS}: didn't match '{prompt}', retrying...]\n")
    else:
        return f"Could not generate satisfactory ASCII art for '{prompt}' after {MAX_ATTEMPTS} attempts."

    tw = shutil.get_terminal_size().columns
    padded = []
    for line in art.splitlines():
        pad = (tw - len(line.rstrip())) // 2
        padded.append(' ' * max(pad, 0) + line.rstrip())
    return '\n'.join(padded)


def main():
    tw = shutil.get_terminal_size().columns
    print("=" * tw)
    print("  ASCII Art Generator")
    print(f"  Generator: {GENERATOR_MODEL} (via OpenRouter)")
    print(f"  Method: Model writes Python code \u2192 runs it \u2192 produces art")
    print(f"  Verification: {VERIFIER_MODEL} (via LM Studio)")
    print(f"  Max attempts per prompt: {MAX_ATTEMPTS}")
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
