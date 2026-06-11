LEVELS = [
    {'name': 'The Underhalls', 'subtitle': 'Tech base, brown/green'},
    {'name': 'The Crypt', 'subtitle': 'Gothic stone, red/orange'},
    {'name': 'The Foundry', 'subtitle': 'Industrial, yellow/grey'},
    {'name': 'The Void', 'subtitle': 'Eldritch, purple/cyan'},
    {'name': 'The Inferno', 'subtitle': 'Hell, lava, BOSS FIGHT', 'is_boss_level': True},
]

header = "╔════════════ SELECT LEVEL ════════════╗"
footer = "╚══════════════════════════════════════╝"
box_w = len(header)
lines = []
lines.append(header)

for li, lvl in enumerate(LEVELS):
    comp = "✓" if li < 2 else " "
    boss_tag = " [BOSS]" if lvl.get('is_boss_level') else ""
    name = f"{comp} Level {li + 1}: {lvl['name']}{boss_tag}"
    sub = lvl['subtitle']
    
    row1 = list("║                                      ║")
    row2 = list("║                                      ║")
    row3 = list("║                                      ║")
    
    # insert text
    x_text = 4
    if li == 1: # selected
        row1[x_text-2] = '►'
        for j,c in enumerate(name): row1[x_text+j] = c
        row1[x_text+len(name)+1] = '◄'
        for j,c in enumerate(sub): row2[x_text+3+j] = c
    else:
        for j,c in enumerate(name): row1[x_text+j] = c
        for j,c in enumerate(sub): row2[x_text+3+j] = c
        
    lines.append("".join(row1))
    lines.append("".join(row2))
    if li < len(LEVELS) - 1:
        lines.append("".join(row3))

lines.append(footer)

for l in lines:
    print(l)
