#!/usr/bin/env python3
"""Create Japanese App Store marketing images from the exact checked-in screenshots."""
from __future__ import annotations

import argparse
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "public/kotohogu/assets/kotohogu-app-store-screenshots"
FONT = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")
REGULAR = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
DEVICES = {
    "iphone_dynamic_island_medium": (1206, 2622),
    "ipad_13_inch": (2064, 2752),
}
# Original screenshots remain untouched, and no invented in-app UI is added.
PAGES = (
    ("01_home.jpg", "毎日の健康習慣", ("小さなセルフケアを、", "みんなでお祝い。"),
     "どうぶつたちと、自分のペースで。", "#fff7e9", "#f5d3d6", "#a73e35"),
    ("02_missions.jpg", "ミッション", ("歩く、話す、体を動かす。", "「できた！」で拍手！"),
     "達成するたび、住民がお祝いしてくれる。", "#fff8e6", "#f5dfa7", "#a55720"),
    ("03_town.jpg", "みんなのまち", ("ことほぎを集めて", "まちの仲間に出会おう"),
     "新しい住民や、行ける場所が増えていく。", "#f5f8e8", "#cfdfbb", "#52734b"),
    ("04_history.jpg", "振り返り", ("できたことを", "カレンダーで振り返る"),
     "毎日できなくても大丈夫。あなたのペースで。", "#fff6e9", "#f1d9c2", "#935131"),
)

def rgb(s):
    return tuple(int(s[i:i+2], 16) for i in (1, 3, 5))

def font(path, size):
    # The first face of the Noto CJK collection is Japanese.
    return ImageFont.truetype(str(path), size, index=0)

def fit(draw, lines, size, width, path=FONT):
    while size >= 12:
        f = font(path, size)
        if all(draw.textbbox((0, 0), line, font=f)[2] - draw.textbbox((0, 0), line, font=f)[0] <= width for line in lines):
            return f
        size -= 1
    raise ValueError(f"Unable to fit text: {lines!r}")

def centered(draw, text, x, y, f, fill):
    l, t, r, b = draw.textbbox((0, 0), text, font=f)
    draw.text((round(x - (r-l)/2 - l), round(y - (b-t)/2 - t)), text, font=f, fill=fill)

def flower(draw, x, y, r, color):
    for i in range(5):
        a = i * 2 * math.pi / 5 - math.pi/2
        px, py = x + math.cos(a)*r*.56, y + math.sin(a)*r*.56
        p = r*.45
        draw.ellipse((px-p, py-p, px+p, py+p), fill=color)
    p = r*.17
    draw.ellipse((x-p,y-p,x+p,y+p), fill="#fff9ed")

def render(original, size, page):
    name, tag, lines, subtitle, top, bottom, accent = page
    w, h = size
    a, b = rgb(top), rgb(bottom)
    canvas = Image.new("RGB", size)
    d = ImageDraw.Draw(canvas)
    for y in range(h):
        t = (y/(h-1))**1.4
        d.line((0,y,w,y), fill=tuple(round(x+(z-x)*t) for x,z in zip(a,b)))
    # Restrained decorations outside the authentic screenshot.
    for x,y,r in ((.045,.045,.032),(.94,.095,.025),(.06,.37,.025),
                  (.94,.42,.034),(.045,.67,.036),(.96,.79,.028),(.07,.94,.023)):
        flower(d, w*x, h*y, w*r, bottom)
    ink = "#623323"
    label = font(FONT, round(min(w*.037,h*.029)))
    label_width = d.textbbox((0,0),tag,font=label)[2] + round(w*.09)
    cy = round(h*.034)
    pill_h = round(h*.036)
    d.rounded_rectangle((round((w-label_width)/2),cy-pill_h//2,
                         round((w+label_width)/2),cy+pill_h//2),
                        radius=pill_h//2, fill=accent)
    centered(d,tag,w/2,cy,label,"#fffdf6")
    headline = fit(d, lines, round(min(w*.09,h*.059)), round(w*.91))
    step = round(headline.size*1.25)
    center_y = round(h*.113)
    for i,line in enumerate(lines):
        centered(d,line,w/2,center_y + (i-.5)*step,headline,ink)
    sub = fit(d, (subtitle,), round(min(w*.038,h*.028)), round(w*.90), REGULAR)
    centered(d,subtitle,w/2,round(h*.202),sub,ink)
    # Scale entire screenshot uniformly without cropping, overlaying or reconstructing it.
    y = round(h*.247)
    screen_h = round(h*.73)
    screen_w = round(screen_h*w/h)
    x = (w-screen_w)//2
    frame = max(6,round(w*.009))
    shadow = Image.new("RGBA",size)
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((x-frame,y-frame+round(h*.006),x+screen_w+frame,
                          y+screen_h+frame+round(h*.006)),
                         radius=round(w*.025),fill=(90,48,28,80))
    shadow = shadow.filter(ImageFilter.GaussianBlur(round(w*.014)))
    canvas = Image.alpha_composite(canvas.convert("RGBA"),shadow).convert("RGB")
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((x-frame,y-frame,x+screen_w+frame,y+screen_h+frame),
                        radius=round(w*.022),fill="#784b3b")
    canvas.paste(original.resize((screen_w,screen_h),Image.Resampling.LANCZOS),(x,y))
    return canvas

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args = p.parse_args()
    for f in (FONT,REGULAR):
        if not f.is_file():
            raise FileNotFoundError(f)
    if args.output.exists():
        raise FileExistsError(f"Output must be a new directory: {args.output}")
    # Validate every input before any output is written.
    for device,size in DEVICES.items():
        for page in PAGES:
            path=SOURCE/device/page[0]
            with Image.open(path) as im:
                if im.format!="JPEG" or im.mode!="RGB" or im.size!=size:
                    raise ValueError(f"{path}: expected JPEG RGB {size}, got {im.format} {im.mode} {im.size}")
                im.load()
    for device,size in DEVICES.items():
        dest=args.output/device
        dest.mkdir(parents=True)
        for page in PAGES:
            with Image.open(SOURCE/device/page[0]) as im:
                result=render(im,size,page)
            path=dest/Path(page[0]).with_suffix(".png")
            result.save(path,format="PNG",optimize=True)
            with Image.open(path) as check:
                if check.format!="PNG" or check.mode!="RGB" or check.size!=size:
                    raise ValueError(f"Incorrect output {path}: {check.format} {check.mode} {check.size}")
                check.verify()
            print(f"{path}: {size[0]} x {size[1]}")
    count=len(list(args.output.rglob("*.png")))
    if count != len(DEVICES)*len(PAGES):
        raise RuntimeError(f"Expected 8 PNGs, got {count}")

if __name__=="__main__":
    main()
