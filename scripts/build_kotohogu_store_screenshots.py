#!/usr/bin/env python3
"""Create marketing previews from the exact checked-in screenshots."""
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
    "android": (1080, 1920),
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

# iPhone-size previews use three explicitly selected Android captures.
# iPad retains its four native screenshots until new iPad captures exist.
# Each entry declares its source, output, format, dimensions and copy.
HOME, MISSIONS, TOWN, HISTORY = PAGES
CELEBRATION = ("celebration", "できた！", ("みんなが拍手して", "お祝い！"),
               "小さな達成も、まちのみんなが祝ってくれる。", "#fff5e4", "#f3d0bd", "#a35b32")
CONVERSATION = ("conversation", "仲間との会話", ("個性豊かな仲間と", "おしゃべりしよう"),
                "まちを歩いて、いろんな仲間に出会おう。", "#f3f1fa", "#ded4ec", "#76548e")
IPHONE_SIZE = DEVICES["iphone_dynamic_island_medium"]
IPAD_SIZE = DEVICES["ipad_13_inch"]
ANDROID_SIZE = (1080, 2400)
DEVICE_PAGES = {
    "iphone_dynamic_island_medium": (
        ("01_home.png", "01_home.png", "PNG", ANDROID_SIZE, HOME),
        ("02_missions.jpg", "02_missions.png", "JPEG", IPHONE_SIZE, MISSIONS),
        ("03_celebration.png", "03_celebration.png", "PNG", ANDROID_SIZE, CELEBRATION),
        ("04_town.jpg", "04_town.png", "JPEG", IPHONE_SIZE, TOWN),
        ("05_conversation.png", "05_conversation.png", "PNG", ANDROID_SIZE, CONVERSATION),
        ("06_history.jpg", "06_history.png", "JPEG", IPHONE_SIZE, HISTORY),
    ),
    "android": tuple(
        (name, name, "PNG", ANDROID_SIZE, page)
        for name, page in (
            ("01_home.png", HOME),
            ("02_missions.png", MISSIONS),
            ("03_celebration.png", CELEBRATION),
            ("04_town.png", TOWN),
            ("05_conversation.png", CONVERSATION),
            ("06_history.png", HISTORY),
        )
    ),
    "ipad_13_inch": tuple(
        (page[0], Path(page[0]).with_suffix(".png").name, "JPEG", IPAD_SIZE, page)
        for page in PAGES
    ),
}

def load_source(path, expected_format, expected_size):
    with Image.open(path) as im:
        if im.format != expected_format or im.size != expected_size:
            raise ValueError(
                f"{path}: expected {expected_format} {expected_size}, "
                f"got {im.format} {im.mode} {im.size}"
            )
        im.load()
        if im.mode == "RGB":
            return im.copy()
        # Opaque RGBA PNGs are explicitly supported; no transparency is discarded.
        if expected_format == "PNG" and im.mode == "RGBA":
            if im.getchannel("A").getextrema() == (255, 255):
                return im.convert("RGB")
            raise ValueError(f"{path}: PNG contains non-opaque pixels")
        raise ValueError(f"{path}: unsupported mode {im.mode} for {expected_format}")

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

def render(original, size, page, *, compact=False):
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
    if compact:
        # Google Play: keep the headline within the top 14% and maximize the UI.
        headline = fit(d, lines, round(min(w*.075, h*.039)), round(w*.92))
        step = round(headline.size*1.18)
        for i, line in enumerate(lines):
            centered(d, line, w/2, h*.073 + (i-.5)*step, headline, ink)
        box_y = round(h*.15)
        box_h = round(h*.83)
    else:
        box_y = round(h*.247)
        box_h = round(h*.73)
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
    box_w = round(box_h*w/h)
    scale = min(box_w/original.width, box_h/original.height)
    screen_w = round(original.width*scale)
    screen_h = round(original.height*scale)
    x = (w-screen_w)//2
    y = box_y + (box_h-screen_h)//2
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
    if DEVICE_PAGES.keys() != DEVICES.keys():
        raise ValueError("Device and page definitions do not match")
    for device, pages in DEVICE_PAGES.items():
        if len({entry[1] for entry in pages}) != len(pages):
            raise ValueError(f"Duplicate output names for {device}")
        for source, output, expected_format, expected_size, page in pages:
            load_source(SOURCE/device/source, expected_format, expected_size)
    for device,size in DEVICES.items():
        dest=args.output/device
        dest.mkdir(parents=True)
        for source, output, expected_format, expected_size, page in DEVICE_PAGES[device]:
            im = load_source(SOURCE/device/source, expected_format, expected_size)
            result = render(im,size,page,compact=(device == "android"))
            path=dest/output
            result.save(path,format="PNG",optimize=True)
            if device == "android" and path.stat().st_size > 8_000_000:
                raise ValueError(f"{path}: exceeds Google Play 8 MB limit")
            with Image.open(path) as check:
                if check.format!="PNG" or check.mode!="RGB" or check.size!=size:
                    raise ValueError(f"Incorrect output {path}: {check.format} {check.mode} {check.size}")
                check.verify()
            print(f"{path}: {size[0]} x {size[1]}")
    count=len(list(args.output.rglob("*.png")))
    expected_count = sum(len(pages) for pages in DEVICE_PAGES.values())
    if count != expected_count:
        raise RuntimeError(f"Expected {expected_count} PNGs, got {count}")

if __name__=="__main__":
    main()
