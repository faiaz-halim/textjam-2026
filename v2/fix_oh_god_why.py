with open('meme/characters.py', 'r') as f:
    content = f.read()

import re

# Find OH_GOD_WHY_ART block and remove the text at the top
content = re.sub(
    r'(OH_GOD_WHY_ART = r\"\"\"\n)─▄▀▀▀▀▄─█──█────▄▀▀█─▄▀▀▀▀▄─█▀▀▄\n─█────█─█──█────█────█────█─█──█   \n─█────█─█▀▀█────█─▄▄─█────█─█──█   \n─▀▄▄▄▄▀─█──█────▀▄▄█─▀▄▄▄▄▀─█▄▄▀   \n  \n',
    r'\1',
    content
)

with open('meme/characters.py', 'w') as f:
    f.write(content)
