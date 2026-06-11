#!/usr/bin/env python3
"""Terminal screensaver — emoji farm animals navigating a randomly generated terrain."""

import os
import random
import select
import shutil
import sys
import termios
import time
import tty

CSI = '\033['
HIDE = CSI + '?25l'
SHOW = CSI + '?25h'
DISABLE_WRAP = CSI + '?7l'
ENABLE_WRAP = CSI + '?7h'
CLEAR = CSI + '2J' + CSI + '3J'
HOME = CSI + 'H'

def pos(x: int, y: int) -> str:
    return f'{CSI}{y};{x}H'

def term_size() -> tuple[int, int]:
    s = shutil.get_terminal_size()
    return s.columns, s.lines

# Group animals by the terrain they are allowed to traverse
ANIMALS_TERRAIN = {
    'G': ['🐄', '🐑', '🐎', '🐇', '🐐', '🐏', '🐴', '🦙', '🐮', '🐛'], # Grass
    'P': ['🐷', '🐓', '🐕', '🐱', '🐖', '🐔', '🐤', '🐣', '🐥', '🐩'], # Path/Dirt
    'W': ['🦆', '🐸', '🐢', '🐟', '🐡', '🦢']                          # Water
}

class Bouncer:
    def __init__(self, emoji, x, y, dx, dy, terrain):
        self.emoji = emoji
        self.x = float(x)
        self.y = float(y)
        self.dx = dx
        self.dy = dy
        self.terrain = terrain
        self.stuck_frames = 0

    @property
    def ix(self):
        return int(self.x)

    @property
    def iy(self):
        return int(self.y)

    def update(self, w, h, terrain_grid):
        # We constrain the right bound to w - 2 because emojis are double-width
        max_x = w - 2
        max_y = h - 1

        # Test X movement
        next_x = self.x + self.dx
        ix, iy = int(next_x), int(self.y)
        if 0 <= ix <= max_x and 0 <= iy <= max_y and terrain_grid[iy][ix] == self.terrain:
            self.x = next_x
        else:
            self.dx = -self.dx
            self.x += self.dx * 0.1 # Slight push backwards to prevent edge-sticking

        # Test Y movement
        next_y = self.y + self.dy
        ix, iy = int(self.x), int(next_y)
        if 0 <= ix <= max_x and 0 <= iy <= max_y and terrain_grid[iy][ix] == self.terrain:
            self.y = next_y
        else:
            self.dy = -self.dy
            self.y += self.dy * 0.1

        # Clamp physically to grid in case of weird math/resizes
        self.x = max(0.0, min(self.x, float(max_x)))
        self.y = max(0.0, min(self.y, float(max_y)))

        # Anti-stick safeguard
        cix, ciy = int(self.x), int(self.y)
        if not (0 <= cix <= max_x and 0 <= ciy <= max_y and terrain_grid[ciy][cix] == self.terrain):
            self.stuck_frames += 1
            if self.stuck_frames > 5:
                # Teleport to a random valid location within their zone
                for _ in range(50):
                    rx = random.randint(0, max_x)
                    ry = random.randint(0, max_y)
                    if terrain_grid[ry][rx] == self.terrain:
                        self.x = rx + 0.5
                        self.y = ry + 0.5
                        self.stuck_frames = 0
                        break
        else:
            self.stuck_frames = 0

def generate_map(w, h):
    terrain_grid = [['G' for _ in range(w)] for _ in range(h)]

    # Carve paths (Dirt)
    num_paths = max(1, (w * h) // 300)
    for _ in range(num_paths):
        px, py = random.randint(0, w-1), random.randint(0, h-1)
        length = random.randint(20, 80)
        for _ in range(length):
            terrain_grid[py][px] = 'P'
            d = random.choice([(0,1), (0,-1), (1,0), (-1,0), (1,1), (-1,-1)])
            px = max(0, min(w-1, px + d[0]))
            py = max(0, min(h-1, py + d[1]))

    # Carve water blobs
    num_lakes = max(1, (w * h) // 400)
    for _ in range(num_lakes):
        cx, cy = random.randint(0, w-1), random.randint(0, h-1)
        radius = random.randint(4, 10)
        for y in range(max(0, cy - radius), min(h, cy + radius + 1)):
            for x in range(max(0, cx - radius), min(w, cx + radius + 1)):
                if (x - cx)**2 + (y - cy)**2 <= radius**2 + random.randint(-2, 2):
                    terrain_grid[y][x] = 'W'

    # Build the rendering strings based on assigned map type
    render_grid = [[' ' for _ in range(w)] for _ in range(h)]
    for y in range(h):
        for x in range(w):
            t = terrain_grid[y][x]
            if t == 'G':
                ch = random.choice([' ', ' ', ' ', '.', '`'])
                render_grid[y][x] = f'\033[48;5;22m\033[38;5;34m{ch}\033[0m'
            elif t == 'W':
                ch = random.choice([' ', '~', ' '])
                render_grid[y][x] = f'\033[48;5;26m\033[38;5;39m{ch}\033[0m'
            elif t == 'P':
                ch = random.choice([' ', '.', ' '])
                render_grid[y][x] = f'\033[48;5;94m\033[38;5;130m{ch}\033[0m'

    return terrain_grid, render_grid

def draw_full_map(render_grid):
    parts = []
    h = len(render_grid)
    w = len(render_grid[0])
    for y in range(h):
        row = []
        for x in range(w):
            row.append(render_grid[y][x])
        parts.append(pos(1, y + 1) + ''.join(row))
    sys.stdout.write(''.join(parts))
    sys.stdout.flush()

def make_scene(w, h, terrain_grid):
    valid_cells = {'G': [], 'P': [], 'W': []}
    for y in range(h):
        for x in range(w - 2): # Avoid spawning on extreme right edge
            t = terrain_grid[y][x]
            if t in valid_cells:
                valid_cells[t].append((x, y))

    animals = []
    count = min(60, max(15, (w * h) // 100))
    for _ in range(count):
        terrain = random.choice(['G', 'P', 'W'])
        if not valid_cells[terrain]:
            continue
        emoji = random.choice(ANIMALS_TERRAIN[terrain])
        x, y = random.choice(valid_cells[terrain])
        speed = random.uniform(0.4, 1.2)
        dx = speed * random.choice([-1, 1]) * random.uniform(0.5, 1.0)
        dy = speed * random.choice([-1, 1]) * random.uniform(0.5, 1.0)
        animals.append(Bouncer(emoji, x + 0.5, y + 0.5, dx, dy, terrain))
    return animals

def mode_saver():
    w, h = term_size()
    if w < 8 or h < 4:
        sys.stdout.write(CLEAR + HOME)
        sys.stdout.write(f"Terminal too small ({w}x{h}).\n")
        sys.stdout.flush()
        return

    # Disable wrap to prevent terminal from scrolling when drawing at boundaries
    sys.stdout.write(HIDE + DISABLE_WRAP + CLEAR + HOME)
    sys.stdout.flush()

    terrain_grid, render_grid = generate_map(w, h)
    draw_full_map(render_grid)
    animals = make_scene(w, h, terrain_grid)

    fd = sys.stdin.fileno()
    old_attr = termios.tcgetattr(fd)
    new_attr = termios.tcgetattr(fd)
    new_attr[tty.IFLAG] &= ~(termios.BRKINT | termios.ICRNL |
                              termios.INPCK | termios.ISTRIP |
                              termios.IXON)
    new_attr[tty.CFLAG] |= termios.CS8
    new_attr[tty.LFLAG] &= ~(termios.ECHO | termios.ICANON |
                              termios.IEXTEN | termios.ISIG)
    cc = new_attr[tty.CC]
    if hasattr(termios, 'VMIN'):
        cc[termios.VMIN] = 1
    if hasattr(termios, 'VTIME'):
        cc[termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSADRAIN, new_attr)

    old_positions = set()
    try:
        while True:
            if select.select([sys.stdin], [], [], 0) == ([sys.stdin], [], []):
                sys.stdin.read(1)
                break

            new_w, new_h = term_size()
            if new_w != w or new_h != h:
                w, h = new_w, new_h
                if w < 8 or h < 4:
                    continue
                sys.stdout.write(CLEAR + HOME)
                terrain_grid, render_grid = generate_map(w, h)
                draw_full_map(render_grid)
                animals = make_scene(w, h, terrain_grid)
                old_positions.clear()

            parts = []
            new_positions = set()

            for a in animals:
                a.update(w, h, terrain_grid)

            # Collect new positions (last animal wins collisions visually)
            new_pos = {}
            for a in animals:
                ix, iy = a.ix, a.iy
                if 0 <= ix < w - 1 and 0 <= iy < h:
                    new_pos[(ix, iy)] = a.emoji
                    new_positions.add((ix, iy))

            # Redraw original map tile over old unoccupied positions
            for ox, oy in old_positions:
                if (ox, oy) not in new_positions:
                    if 0 <= oy < h and 0 <= ox < w:
                        parts.append(pos(ox + 1, oy + 1) + render_grid[oy][ox])
                        # Draw the immediate right neighbour too in case of double-width emoji wiping
                        nx = ox + 1
                        if nx < w and (nx, oy) not in new_positions:
                            parts.append(pos(nx + 1, oy + 1) + render_grid[oy][nx])

            # Draw current positions
            for (ix, iy), emoji in new_pos.items():
                if 0 <= iy < h and 0 <= ix < w - 1:
                    parts.append(pos(ix + 1, iy + 1) + emoji)

            sys.stdout.write(''.join(parts))
            sys.stdout.flush()
            time.sleep(0.04)
            old_positions = new_positions

    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_attr)
        # Re-enable line wrap on exit to keep user's terminal normal
        sys.stdout.write(ENABLE_WRAP + SHOW + CLEAR + HOME)
        sys.stdout.flush()

def main():
    if '--help' in sys.argv or '-h' in sys.argv:
        print("Terminal Animal Farm Screensaver")
        print()
        print("Usage:")
        print(f"  python3 {os.path.basename(sys.argv[0])}         Run")
        print(f"  python3 {os.path.basename(sys.argv[0])} --help  This help")
        print()
        print("Watch an active generated farm where emoji animals stay within")
        print("their preferred terrain zones. Press any key to exit.")
        return

    mode_saver()

if __name__ == '__main__':
    main()
