#!/usr/bin/env python3
"""
🐾 Terminal Farm Screensaver 🐾

A random farm map is generated each time with animals in appropriate zones.
Cows graze in the pasture, chickens peck in the coop, pigs root in the sty,
and each animal wanders naturally within its designated area.
Press any key to exit.
"""

import os
import random
import select
import shutil
import sys
import termios
import time
import tty

# ---------------------------------------------------------------------------
# Emoji pools
# ---------------------------------------------------------------------------
ANIMALS = {
    'cow':     '🐄', 'sheep':   '🐑', 'horse':   '🐎',
    'pig':     '🐷', 'chicken': '🐓', 'rabbit':  '🐇',
    'goat':    '🐐', 'duck':    '🦆', 'dog':     '🐕',
    'cat':     '🐱',
}
CROPS = ['🌿', '🌾', '🌱', '🌿']
FLOWERS = ['🌻', '🌷', '🌸', '🌼', '🌺']
TREES = ['🌳', '🌲']
WATER = '～'

# Box-drawing fence parts
FENCE = {'h': '─', 'v': '│', 'tl': '┌', 'tr': '┐', 'bl': '└', 'br': '┘'}

# ---------------------------------------------------------------------------
# ANSI helpers
# ---------------------------------------------------------------------------
CSI = '\033['
HIDE = CSI + '?25l'
SHOW = CSI + '?25h'
CLEAR = CSI + '2J'
HOME = CSI + 'H'
RESET = CSI + '0m'
DIM = CSI + '2m'


def pos(x: int, y: int) -> str:
    return f'{CSI}{y};{x}H'


def term_size() -> tuple[int, int]:
    s = shutil.get_terminal_size()
    return s.columns, s.lines


# ---------------------------------------------------------------------------
# Farm generator
# ---------------------------------------------------------------------------
def make_farm(w: int, h: int):
    """Return (bg_grid, animal_list).  bg_grid[y][x] is the static
    background character; animal_list contains Animal instances."""

    bg = [[' ' for _ in range(w)] for _ in range(h)]

    def fill(x1, y1, x2, y2, chars, prob=1.0):
        for y in range(max(0, y1), min(h, y2 + 1)):
            for x in range(max(0, x1), min(w, x2 + 1)):
                if random.random() < prob:
                    bg[y][x] = random.choice(chars if isinstance(chars, list) else [chars])

    def draw_box(x1, y1, x2, y2):
        """Draw a box with box-drawing characters ┌┐└┘│─."""
        for x in range(x1, x2 + 1):
            if 0 <= y1 < h and 0 <= x < w: bg[y1][x] = FENCE['h']
            if 0 <= y2 < h and 0 <= x < w: bg[y2][x] = FENCE['h']
        for y in range(y1, y2 + 1):
            if 0 <= y < h and 0 <= x1 < w: bg[y][x1] = FENCE['v']
            if 0 <= y < h and 0 <= x2 < w: bg[y][x2] = FENCE['v']
        if 0 <= y1 < h and 0 <= x1 < w: bg[y1][x1] = FENCE['tl']
        if 0 <= y1 < h and 0 <= x2 < w: bg[y1][x2] = FENCE['tr']
        if 0 <= y2 < h and 0 <= x1 < w: bg[y2][x1] = FENCE['bl']
        if 0 <= y2 < h and 0 <= x2 < w: bg[y2][x2] = FENCE['br']

    # ---- zone geometry ---------------------------------------------------
    # All sections are sized proportionally so they work at any terminal size
    # while keeping the farm visually balanced.

    title_row = 0
    body_top = 1

    # === Barn (top-left small box) ===
    barn_w = min(5, w // 6)
    barn_h = min(3, (h - 2) // 6)
    barn_x1 = 2
    barn_y1 = body_top + 1
    barn_x2 = barn_x1 + barn_w - 1
    barn_y2 = barn_y1 + barn_h - 1

    # === Pens (right side, 3 stacked) ===
    pen_w = min(5, w // 7)
    pen_x1 = max(w - pen_w - 2, barn_x2 + 6)
    pen_x2 = pen_x1 + pen_w - 1
    pen_h = 3                        # each pen is 3 rows tall
    pen_gap = 1                      # 1 blank row between pens
    pen_y1 = body_top + 1
    # How many pens fit vertically?
    max_pens = min(3, (h - pen_y1 - 3) // (pen_h + pen_gap))

    # Build pen_defs (position + metadata) but defer drawing until after base fill
    pen_defs = []
    for i in range(max_pens):
        name, emoji_key = [('coop', 'chicken'), ('sty', 'pig'), ('hutch', 'rabbit')][i]
        py1 = pen_y1 + i * (pen_h + pen_gap)
        py2 = py1 + pen_h          # pen_h includes border rows
        ix1, ix2 = pen_x1 + 1, pen_x2 - 1
        iy1, iy2 = py1 + 1, py2 - 1
        if ix1 >= ix2 or iy1 > iy2 or py2 >= h - 2:
            continue
        pen_defs.append(((pen_x1, py1, pen_x2, py2), (ix1, ix2, iy1, iy2), name, ANIMALS[emoji_key]))

    # === Pasture (centre, between barn and pens, takes ~45% of height) ===
    pasture_x1 = barn_x2 + 3
    pasture_y1 = body_top
    pasture_x2 = pen_x1 - 2
    pasture_h = max(5, min(int((h - 2) * 0.45), h - 8))
    pasture_y2 = pasture_y1 + pasture_h - 1
    # Clamp so pasture doesn't exceed pens height
    if max_pens > 0:
        last_pen_bottom = pen_y1 + (max_pens - 1) * (pen_h + pen_gap) + pen_h - 1
        pasture_y2 = min(pasture_y2, last_pen_bottom)

    # === Pond (below barn, left side) ===
    pond_y = max(pasture_y2 + 1, barn_y2 + 3)
    pond_h = 3
    if pond_y + pond_h < h - 2:
        pond_w = min(5, w // 5)
        pond_x1 = 1
        pond_x2 = pond_x1 + pond_w - 1
        pond_y2 = pond_y + pond_h - 1
    else:
        pond_x1 = pond_x2 = pond_y = pond_y2 = 0

    # === Lower field (remaining rows below pond/pasture) ===
    lower_y = pond_y2 + 2 if pond_y2 > 0 else pasture_y2 + 2
    if lower_y < body_top + 1:
        lower_y = pasture_y2 + 2
    lower_y = min(lower_y, h - 3)

    # ---- 1. Base terrain (grass) -----------------------------------------
    fill(0, body_top, w - 1, h - 1, CROPS, 0.88)

    # ---- 2. Title row ----------------------------------------------------
    title = "🐾  Farm Screensaver — press any key to exit  🐾"
    if w >= len(title):
        sx = (w - len(title)) // 2
        for i, ch in enumerate(title):
            if 0 <= sx + i < w:
                bg[title_row][sx + i] = ch

    # ---- 3. Sky (sparse clouds) ------------------------------------------
    for _ in range(2):
        cx = random.randint(3, w - 4)
        cy = random.randint(body_top, min(body_top + 1, h - 1))
        if bg[cy][cx] == ' ':
            bg[cy][cx] = random.choice(['☁️', '☁️', '🌤', ' '])

    # ---- 4. Barn ---------------------------------------------------------
    draw_box(barn_x1, barn_y1, barn_x2, barn_y2)
    fill(barn_x1 + 1, barn_y1 + 1, barn_x2 - 1, barn_y2 - 1, ' ', 1.0)
    if barn_h >= 2:
        mid_x = (barn_x1 + barn_x2) // 2
        bg[barn_y1 + 1][mid_x] = '🏚'
        if barn_w >= 4:
            bg[barn_y1 + 1][barn_x1 + 2] = '🚜'
    dog_x, dog_y = barn_x2 + 1, barn_y1 + 1
    cat_x, cat_y = barn_x2, barn_y2

    # ---- 5. Pasture ------------------------------------------------------
    draw_box(pasture_x1, pasture_y1, pasture_x2, pasture_y2)
    fill(pasture_x1 + 1, pasture_y1 + 1, pasture_x2 - 1, pasture_y2 - 1, CROPS, 0.92)
    for _ in range(4):
        fx = random.randint(pasture_x1 + 2, pasture_x2 - 2)
        fy = random.randint(pasture_y1 + 2, pasture_y2 - 2)
        bg[fy][fx] = random.choice(FLOWERS)

    # ---- 6. Pens (drawn after base fill so boxes survive) ----------------
    for (box_coords, inner_coords, name, animal) in pen_defs:
        px1, py1, px2, py2 = box_coords
        ix1, ix2, iy1, iy2 = inner_coords
        draw_box(px1, py1, px2, py2)
        fill(ix1, iy1, ix2, iy2, ['🟫', '🌾'], 0.6)

    # ---- 7. Path (dirt track from barn to pasture gate) ------------------
    path_y = barn_y2 + 1
    path_chars = ['·', '·', '🟫']
    if path_y < h:
        for px in range(barn_x1, pasture_x2 + 1):
            if 0 <= path_y < h and 0 <= px < w:
                bg[path_y][px] = random.choice(path_chars)
        if path_y + 1 < h:
            for px in range(barn_x1 + 2, min(pasture_x1 + 4, w)):
                if 0 <= path_y + 1 < h and 0 <= px < w:
                    bg[path_y + 1][px] = random.choice(path_chars)

    # ---- 8. Pond ---------------------------------------------------------
    if pond_x2 > pond_x1:
        fill(pond_x1, pond_y, pond_x2, pond_y + 2, ' ', 1.0)
        for py in range(pond_y, min(h, pond_y + 3)):
            for px in range(pond_x1, min(w, pond_x2 + 1)):
                bg[py][px] = WATER if (px + py) % 3 != 0 else ' '
        for px in range(pond_x1 - 1, pond_x2 + 2):
            if 0 <= pond_y + 3 < h and 0 <= px < w:
                bg[pond_y + 3][px] = '🟫'

    # ---- 9. Trees --------------------------------------------------------
    placed_trees = []
    for _ in range(3):
        for attempt in range(10):
            tx = random.randint(2, w - 3)
            ty = random.randint(body_top + 1, h - 2)
            if bg[ty][tx] in (' ', '🌿', '🌾', '🌱'):
                bg[ty][tx] = random.choice(TREES)
                placed_trees.append((tx, ty))
                break

    # ---- 10. Bottom decoration -------------------------------------------
    fill(1, max(pond_y2 + 2, lower_y), w - 2, h - 2, FLOWERS + CROPS, 0.3)

    # ======================================================================
    # Animal class & placement
    # ======================================================================
    class Animal:
        MODE_WALK = 0
        MODE_PAUSE = 1
        MODE_GRAZE = 2

        def __init__(self, emoji, x, y, zx1, zx2, zy1, zy2, speed=0.6, graze=False):
            self.emoji = emoji
            self.x = float(x)
            self.y = float(y)
            self.zx1, self.zx2 = zx1, zx2
            self.zy1, self.zy2 = zy1, zy2
            self.base_speed = speed
            self._ix = int(self.x + 0.5)
            self._iy = int(self.y + 0.5)
            self.mode = Animal.MODE_WALK
            self.pause_timer = 0
            self.graze = graze
            self.dir_change = 0
            self.dx = random.choice([-1, 1]) * random.uniform(0.3, speed)
            self.dy = random.choice([-1, 1]) * random.uniform(0.3, speed)

        @property
        def ix(self): return self._ix
        @property
        def iy(self): return self._iy

        def update(self):
            if self.mode == Animal.MODE_PAUSE:
                self.pause_timer -= 1
                if self.pause_timer <= 0:
                    self.mode = Animal.MODE_WALK
                    self.dx = random.choice([-1, 1]) * random.uniform(0.3, self.base_speed)
                    self.dy = random.choice([-1, 1]) * random.uniform(0.3, self.base_speed)
                return

            if self.mode == Animal.MODE_GRAZE:
                self.pause_timer -= 1
                if self.pause_timer <= 0:
                    self.mode = Animal.MODE_WALK
                    self.dx = random.choice([-1, 1]) * random.uniform(0.3, self.base_speed * 0.6)
                    self.dy = random.choice([-1, 1]) * random.uniform(0.3, self.base_speed * 0.6)
                return

            self.dir_change += 1
            if self.dir_change > random.randint(20, 60):
                self.dx = random.choice([-1, 1]) * random.uniform(0.3, self.base_speed)
                self.dy = random.choice([-1, 1]) * random.uniform(0.3, self.base_speed)
                self.dir_change = 0

            self.x += self.dx
            self.y += self.dy

            if self.x <= self.zx1:
                self.x = self.zx1
                self.dx = abs(self.dx)
            elif self.x >= self.zx2:
                self.x = self.zx2
                self.dx = -abs(self.dx)
            if self.y <= self.zy1:
                self.y = self.zy1
                self.dy = abs(self.dy)
            elif self.y >= self.zy2:
                self.y = self.zy2
                self.dy = -abs(self.dy)

            self._ix = int(self.x + 0.5)
            self._iy = int(self.y + 0.5)

            if self.graze and random.random() < 0.008:
                self.mode = Animal.MODE_GRAZE
                self.pause_timer = random.randint(10, 40)
            elif random.random() < 0.005:
                self.mode = Animal.MODE_PAUSE
                self.pause_timer = random.randint(5, 25)

    animals = []

    # ---- Pasture animals -------------------------------------------------
    pz = (pasture_x1 + 1, pasture_x2 - 1, pasture_y1 + 1, pasture_y2 - 1)
    for name, count in [('cow', 2), ('sheep', 3), ('horse', 1)]:
        for _ in range(count):
            ax = random.randint(pz[0], pz[1])
            ay = random.randint(pz[2], pz[3])
            speed = 0.7 if name == 'horse' else 0.4
            animals.append(Animal(ANIMALS[name], ax, ay,
                                  pz[0], pz[1], pz[2], pz[3],
                                  speed=speed, graze=True))

    # ---- Pen animals -----------------------------------------------------
    for (box, inner, name, emoji) in pen_defs:
        ix1, ix2, iy1, iy2 = inner
        cx = random.randint(ix1, ix2)
        cy = random.randint(iy1, iy2)
        a = Animal(emoji, cx, cy, ix1, ix2, iy1, iy2, speed=0.6, graze=False)
        a.dir_change = random.randint(0, 10)
        animals.append(a)

    # ---- Barn animals ----------------------------------------------------
    animals.append(Animal(ANIMALS['dog'], dog_x, dog_y,
                          barn_x1 - 1, barn_x2 + 3,
                          barn_y1, barn_y2,
                          speed=0.4, graze=False))

    animals.append(Animal(ANIMALS['cat'], cat_x, cat_y,
                          barn_x1 - 1, barn_x2 + 2,
                          barn_y1, barn_y2 + 1,
                          speed=0.8, graze=False))

    # ---- Pond animals ----------------------------------------------------
    if pond_x2 > pond_x1:
        for _ in range(2):
            dx = random.randint(pond_x1, pond_x2)
            dy = random.randint(pond_y, pond_y + 2)
            animals.append(Animal(ANIMALS['duck'], dx, dy,
                                  pond_x1, pond_x2, pond_y, pond_y2,
                                  speed=0.5, graze=False))

    # ---- Lower field animals ---------------------------------------------
    if lower_y < h - 1 and w > 4:
        gx = random.randint(2, w - 3)
        gy = lower_y
        animals.append(Animal(ANIMALS['goat'], gx, gy,
                              1, w - 2, lower_y, h - 2,
                              speed=0.6, graze=True))
        if random.random() < 0.4:
            animals.append(Animal(ANIMALS['goat'],
                                  random.randint(3, w - 4), lower_y + 1,
                                  1, w - 2, lower_y, h - 2,
                                  speed=0.5, graze=True))

    return bg, animals


# ---------------------------------------------------------------------------
# Fixed farm dimensions
# ---------------------------------------------------------------------------
FARM_W = 72
FARM_H = 20


def _build_screen(farm_bg, animals, w, h):
    """Build full terminal grid with UI frame + centered farm.

    Layout
    ┌── 🐾 Farm Screensaver ──────── [any key] Exit ──┐   row 0
    │  [content area – farm centred]                    │   rows 1 … h-3
    ├── 🐄×2  🐑×3  🐎×1  🐓×1  🐷×1  🐇×1  🦆×2 ──┤   row h-2
    └──────────────────────────────────────────────────┘   row h-1
    """
    content_y1 = 1
    content_h = h - 3                     # rows 1 … h-3
    content_w = w - 2                     # cols 1 … w-2

    fx = 1 + max(0, (content_w - FARM_W) // 2)
    fy = content_y1 + max(0, (content_h - FARM_H) // 2)

    # ---- terminal background (grass) ---------------------------------
    bg = [[' ' for _ in range(w)] for _ in range(h)]
    for y in range(h):
        row = bg[y]
        for x in range(w):
            row[x] = random.choice(CROPS)

    # ---- blit farm into content area ---------------------------------
    c_h = min(FARM_H, h - fy)
    c_w = min(FARM_W, w - fx)
    for y in range(c_h):
        src = farm_bg[y]
        dy = fy + y
        for x in range(c_w):
            bg[dy][fx + x] = src[x]

    # ---- offset animals to match -------------------------------------
    for a in animals:
        a.x += fx
        a.y += fy
        a.zx1 += fx
        a.zx2 += fx
        a.zy1 += fy
        a.zy2 += fy
        a._ix += fx
        a._iy += fy

    # ──────────────────────────────────────────────────────────────────
    #  UI frame
    # ──────────────────────────────────────────────────────────────────

    # Side borders  (rows 1 … h-2)
    for y in range(1, h - 1):
        bg[y][0] = '│'
        bg[y][w - 1] = '│'

    # Row 0 – top border + header
    bg[0][0] = '┌'
    bg[0][w - 1] = '┐'
    for x in range(1, w - 1):
        bg[0][x] = '─'

    header_l = '  🐾 Farm Screensaver  '
    header_r = '  [any key] Exit  '
    for i, ch in enumerate(header_l):
        bg[0][2 + i] = ch
    hint_x = w - 1 - len(header_r) - 1
    for i, ch in enumerate(header_r):
        bg[0][hint_x + i] = ch

    # Row h-2 – separator + animal stats
    sep = h - 2
    bg[sep][0] = '├'
    bg[sep][w - 1] = '┤'
    for x in range(1, w - 1):
        bg[sep][x] = '─'

    counts: dict[str, int] = {}
    for a in animals:
        counts[a.emoji] = counts.get(a.emoji, 0) + 1
    stats = '  '.join(f'{e}×{c}' for e, c in sorted(counts.items(),
                                                     key=lambda kv: -kv[1]))
    # Rough visual-width cap (× is narrow, emoji are wide – safe margin)
    max_stats = w - 6
    if len(stats) > max_stats:
        stats = stats[:max_stats - 1] + '…'
    sx = 2 + (w - 4 - len(stats)) // 2
    for i, ch in enumerate(stats):
        bg[sep][sx + i] = ch

    # Row h-1 – bottom border
    bg[h - 1][0] = '└'
    bg[h - 1][w - 1] = '┘'
    for x in range(1, w - 1):
        bg[h - 1][x] = '─'

    return bg


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def mode_farm():
    w, h = term_size()

    if w < FARM_W + 4 or h < FARM_H + 4:
        sys.stdout.write(CLEAR + HOME)
        sys.stdout.write(f"Terminal too small ({w}x{h}); need at least {FARM_W+4}x{FARM_H+4}.\n")
        sys.stdout.flush()
        return

    farm_bg, animals = make_farm(FARM_W, FARM_H)
    bg = _build_screen(farm_bg, animals, w, h)
    bg_str = '\n'.join(''.join(row) for row in bg)

    fd = sys.stdin.fileno()
    old_attr = termios.tcgetattr(fd)
    # Manual raw input mode – keep output processing (OPOST) so \n still
    # becomes \r\n on the wire.  tty.setraw() clears OPOST, which breaks
    # newlines on many terminals.
    new_attr = termios.tcgetattr(fd)
    # Use tty.* constants (macOS termios lacks IFLAG/OFLAG/CFLAG/LFLAG)
    new_attr[tty.IFLAG] &= ~(termios.BRKINT | termios.ICRNL |
                              termios.INPCK | termios.ISTRIP |
                              termios.IXON)
    # keep OFLAG (index 1) unchanged – OPOST stays on
    new_attr[tty.CFLAG] |= termios.CS8
    new_attr[tty.LFLAG] &= ~(termios.ECHO | termios.ICANON |
                              termios.IEXTEN | termios.ISIG)
    new_attr[tty.CC][tty.VMIN] = 1
    new_attr[tty.CC][tty.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSADRAIN, new_attr)

    sys.stdout.write(HIDE + CLEAR + HOME + bg_str)
    sys.stdout.flush()

    old_occupied: set[tuple[int, int]] = set()

    try:
        while True:
            if select.select([sys.stdin], [], [], 0) == ([sys.stdin], [], []):
                sys.stdin.read(1)
                break

            new_w, new_h = term_size()
            if new_w != w or new_h != h:
                w, h = new_w, new_h
                if w < FARM_W + 4 or h < FARM_H + 4:
                    continue
                farm_bg, animals = make_farm(FARM_W, FARM_H)
                bg = _build_screen(farm_bg, animals, w, h)
                bg_str = '\n'.join(''.join(row) for row in bg)
                sys.stdout.write(CLEAR + HOME + bg_str)
                old_occupied.clear()
                continue

            for a in animals:
                a.update()

            occupied = {(a.ix, a.iy) for a in animals}
            parts = []

            for ox, oy in old_occupied:
                if (ox, oy) not in occupied:
                    if 0 <= oy < h and 0 <= ox < w:
                        parts.append(pos(ox + 1, oy + 1) + bg[oy][ox])

            for a in animals:
                if 0 <= a.iy < h and 0 <= a.ix < w:
                    parts.append(pos(a.ix + 1, a.iy + 1) + a.emoji)

            sys.stdout.write(''.join(parts))
            sys.stdout.flush()
            time.sleep(0.05)

            old_occupied = occupied

    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_attr)
        sys.stdout.write(SHOW + CLEAR + HOME)
        sys.stdout.flush()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    if '--help' in sys.argv or '-h' in sys.argv:
        print("🐾 Terminal Farm Screensaver")
        print()
        print("Usage:")
        print(f"  python3 {os.path.basename(sys.argv[0])}     Run the farm screensaver")
        print(f"  python3 {os.path.basename(sys.argv[0])} --help  This help")
        print()
        print("Generates a random farm map each time with animals in appropriate")
        print("zones (cows in the pasture, chickens in the coop, pigs in the sty).")
        print("Each animal wanders naturally. Press any key to exit.")
        return

    mode_farm()


if __name__ == '__main__':
    main()
