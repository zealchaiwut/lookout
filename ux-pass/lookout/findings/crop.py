from PIL import Image
import sys
for n, w in (("desktop-1440", 1440), ("phone-390", 390)):
    p = "ux-pass/lookout/findings/shots/" + n
    im = Image.open(p + ".png")
    print(n, im.size)
    h = im.size[1]
    im.crop((0, 0, w, min(1500, h))).save(p + "-top.png")
    im.crop((0, max(0, h - 900), w, h)).save(p + "-bottom.png")
