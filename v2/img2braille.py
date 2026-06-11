import urllib.request
from PIL import Image, ImageOps, ImageEnhance

def convert_image(url, width=100):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as response:
        with open("temp.png", "wb") as f:
            f.write(response.read())
            
    img = Image.open("temp.png").convert("L")
    img = ImageOps.autocontrast(img)
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(1.5)
    
    w, h = img.size
    aspect = h / float(w)
    height = int(aspect * width * 0.5)
    img = img.resize((width, height))
    
    pixels = img.load()
    threshold = 128
    
    braille_base = 0x2800
    dot_map = [
        [0x01, 0x08],
        [0x02, 0x10],
        [0x04, 0x20],
        [0x40, 0x80]
    ]
    
    result = ""
    for y in range(0, height - 3, 4):
        for x in range(0, width - 1, 2):
            char_val = 0
            for dy in range(4):
                for dx in range(2):
                    if y+dy < height and x+dx < width:
                        if pixels[x+dx, y+dy] < threshold:
                            char_val |= dot_map[dy][dx]
            if char_val == 0:
                result += "⠀"
            else:
                result += chr(braille_base + char_val)
        result += "\n"
    return result

print("Cereal Guy:")
print(convert_image("https://i.imgflip.com/1ur9b0.jpg", 80))
print("Okay Face:")
print(convert_image("https://i.imgflip.com/261o3j.jpg", 80))
print("Yao Ming:")
print(convert_image("https://i.imgflip.com/1g8my4.jpg", 80))
