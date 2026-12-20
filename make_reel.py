import asyncio
import os
import re
import subprocess
import sys
import textwrap
import wave

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
OUT = "out"
HANDLE = "@pythonin30"
NAME_A, NAME_B = "Rahul", "Priya"
VOICE_EDGE = {"A": "en-IN-PrabhatNeural", "B": "en-IN-NeerjaNeural"}
VOICE_ESPEAK = {"A": "en+m3", "B": "en+f3"}
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
PAUSE = 0.35


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


# ---------- reading the script file ----------

def parse_reels():
    if not os.path.exists("scripts.txt"):
        sys.exit("scripts.txt not found.")
    raw = open("scripts.txt", encoding="utf-8").read()
    reels = []
    for block in re.split(r"^\s*---\s*$", raw, flags=re.M):
        items = []
        for line in block.splitlines():
            line = line.strip()
            if not line:
                continue
            m = re.match(r"^(A|B|BAD|GOOD|CODE)\s*:\s*(.*)$", line, re.I)
            if not m:
                print("Skipping line without A:/B:/BAD:/GOOD:/CODE: ->", line[:40])
                continue
            items.append((m.group(1).upper(), m.group(2).replace("\\n", "\n")))
        if any(k in ("A", "B") for k, _ in items):
            reels.append(items)
    if not reels:
        sys.exit("No reels found in scripts.txt. Use lines starting with A: and B:")
    return reels


def build_segments(items):
    segs, code, b_spoke = [], None, False
    for kind, text in items:
        if kind in ("BAD", "GOOD", "CODE"):
            code = (kind, text)
            continue
        segs.append({"who": kind, "text": text, "code": code,
                     "mood": "happy" if b_spoke else "worried"})
        if kind == "B":
            b_spoke = True
    return segs


# ---------- voices ----------

def voice_edge(text, who, path):
    import edge_tts

    async def go():
        await edge_tts.Communicate(text, VOICE_EDGE[who]).save(path)

    asyncio.run(go())
    if not os.path.exists(path) or os.path.getsize(path) < 1000:
        raise RuntimeError("edge-tts made an empty file")


def voice_espeak(text, who, path):
    subprocess.run(["espeak-ng", "-v", VOICE_ESPEAK[who], "-s", "150",
                    "-w", path, text], check=True)


def make_voice(text, who, base):
    try:
        p = base + ".mp3"
        voice_edge(text, who, p)
        src = p
    except Exception as e:
        print("edge-tts failed, using espeak-ng:", e)
        src = base + "_e.wav"
        voice_espeak(text, who, src)
    wav = base + ".wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src,
                    "-ar", "24000", "-ac", "1", "-sample_fmt", "s16", wav],
                   check=True)
    return wav


def wav_duration(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def join_wavs(paths, pause, out):
    with wave.open(paths[0]) as w0:
        params = w0.getparams()
    silence = b"\x00\x00" * int(params.framerate * pause)
    with wave.open(out, "wb") as o:
        o.setparams(params)
        for p in paths:
            with wave.open(p) as w:
                o.writeframes(w.readframes(w.getnframes()))
            o.writeframes(silence)


# ---------- drawing ----------

def make_bg():
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(27 + 45 * k), int(38 - 5 * k), int(90 + 15 * k)))
    d.polygon([(0, 1000), (260, 880), (360, 1920), (0, 1920)], fill=(36, 52, 110))
    d.polygon([(W, 900), (800, 820), (700, 1920), (W, 1920)], fill=(88, 48, 130))
    return img


BG = None


def shade(c, k):
    return tuple(max(0, min(255, v + k)) for v in c)


def draw_char(d, cx, cy, s, who, mouth, mood):
    def t(x, y):
        return (cx + (x - 512) * s, cy + (y - 500) * s)

    def poly(pts, fill):
        d.polygon([t(*p) for p in pts], fill=fill)

    def ell(x, y, rx, ry, fill):
        a, b = t(x - rx, y - ry), t(x + rx, y + ry)
        d.ellipse([a, b], fill=fill)

    lw = max(2, int(12 * s))
    skin = (240, 166, 124) if who == "A" else (236, 174, 142)
    shirt = (47, 111, 98) if who == "A" else (74, 79, 181)
    hair = (58, 34, 48) if who == "A" else (30, 26, 43)

    poly([(264, 1024), (330, 860), (512, 825), (694, 860), (760, 1024)], shirt)
    poly([(330, 860), (512, 825), (512, 1024), (264, 1024)], shade(shirt, -14))
    poly([(450, 740), (574, 740), (590, 830), (512, 872), (434, 830)], shade(skin, -28))

    if who == "B":
        poly([(250, 450), (222, 780), (336, 810), (336, 480)], hair)
        poly([(774, 450), (802, 780), (688, 810), (688, 480)], hair)

    poly([(262, 470), (232, 520), (262, 580), (285, 540)], shade(skin, -20))
    poly([(762, 470), (792, 520), (762, 580), (739, 540)], shade(skin, -20))

    pts = [(512, 250), (680, 300), (760, 470), (720, 650), (600, 760),
           (512, 790), (424, 760), (304, 650), (264, 470), (344, 300)]
    offs = [10, 0, -6, -12, -6, -3, 3, 8, 12, 14]
    for i in range(10):
        poly([(512, 500), pts[i], pts[(i + 1) % 10]], shade(skin, offs[i]))

    poly([(250, 480), (262, 330), (380, 215), (512, 180), (512, 300), (384, 335), (304, 410)], hair)
    poly([(512, 180), (650, 212), (762, 330), (774, 480), (720, 410), (640, 335), (512, 300)], shade(hair, -8))
    poly([(380, 215), (512, 180), (450, 260), (360, 280)], shade(hair, 18))
    poly([(512, 180), (650, 212), (600, 270), (512, 255)], shade(hair, 10))
    poly([(344, 300), (512, 300), (470, 350), (330, 380)], shade(hair, 16))
    poly([(512, 300), (680, 300), (700, 370), (560, 350)], hair)
    poly([(262, 330), (344, 300), (330, 400), (250, 480)], shade(hair, -8))
    poly([(762, 330), (680, 300), (694, 400), (774, 480)], hair)

    if mood == "worried":
        poly([(380, 462), (470, 424), (470, 444), (380, 480)], shade(hair, -10))
        poly([(554, 424), (644, 462), (644, 480), (554, 444)], shade(hair, -10))
    else:
        poly([(380, 445), (470, 435), (470, 455), (380, 462)], shade(hair, -10))
        poly([(554, 435), (644, 445), (644, 462), (554, 455)], shade(hair, -10))

    ell(428, 510, 24, 30, (20, 16, 28))
    ell(596, 510, 24, 30, (20, 16, 28))
    ell(420, 498, 8, 8, (255, 255, 255))
    ell(588, 498, 8, 8, (255, 255, 255))

    if who == "B":
        for ex in (428, 596):
            a, b = t(ex - 56, 510 - 56), t(ex + 56, 510 + 56)
            d.ellipse([a, b], outline=(240, 240, 250), width=lw)
        d.line([t(484, 505), t(540, 505)], fill=(240, 240, 250), width=lw)

    poly([(512, 540), (540, 610), (512, 625), (484, 610)], shade(skin, -34))
    poly([(512, 540), (540, 610), (512, 625)], shade(skin, -44))

    if mouth == "closed":
        if mood == "happy":
            pl = [(446, 690), (512, 722), (578, 690)]
        else:
            pl = [(456, 716), (512, 702), (568, 716)]
        d.line([t(*p) for p in pl], fill=(138, 63, 51), width=lw, joint="curve")
    elif mouth == "mid":
        ell(512, 706, 34, 18, (110, 40, 45))
    else:
        ell(512, 712, 44, 36, (110, 40, 45))
        ell(512, 728, 26, 14, (200, 90, 90))

    if mood == "worried" and who == "A":
        poly([(730, 330), (706, 384), (754, 384)], (120, 190, 255))
        ell(730, 388, 24, 24, (120, 190, 255))


def pill(d, cx, cy, label, active):
    f = font(SANS, 40)
    w = d.textlength(label, font=f)
    box = [cx - w / 2 - 28, cy - 34, cx + w / 2 + 28, cy + 34]
    d.rounded_rectangle(box, radius=34,
                        fill=(255, 216, 74) if active else (45, 52, 90))
    d.text((cx, cy), label, font=f, anchor="mm",
           fill=(30, 30, 40) if active else (190, 198, 225))


def draw_bubble(d, text, who, box):
    x0, y0, x1, y1 = box
    fill = (255, 238, 214) if who == "A" else (222, 236, 255)
    d.rounded_rectangle(box, radius=54, fill=fill)
    tx = 290 if who == "A" else 790
    d.polygon([(tx - 34, y0 + 2), (tx + 34, y0 + 2), (tx, y0 - 52)], fill=fill)
    for size in (64, 58, 52, 46, 40, 36, 32):
        f = font(SANS, size)
        wrapped = textwrap.fill(text, width=max(8, int((x1 - x0 - 90) / (size * 0.62))))
        bb = d.multiline_textbbox((0, 0), wrapped, font=f, spacing=14)
        if bb[3] - bb[1] <= (y1 - y0 - 70) and bb[2] - bb[0] <= (x1 - x0 - 80):
            break
    d.multiline_text(((x0 + x1) / 2, (y0 + y1) / 2), wrapped, font=f, anchor="mm",
                     align="center", spacing=14, fill=(25, 28, 45))


def draw_code(d, code, box):
    kind, text = code
    color, label = {"BAD": ((235, 80, 80), "BEFORE"),
                    "GOOD": ((70, 200, 120), "AFTER"),
                    "CODE": ((95, 180, 255), "CODE")}[kind]
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=40, fill=(14, 17, 30), outline=color, width=8)
    d.text((x0 + 50, y0 + 20), label, font=font(SANS, 38), fill=color, anchor="la")
    lines = text.split("\n")
    longest = max(len(l) for l in lines)
    for size in (46, 42, 38, 34, 30, 26):
        if (longest * size * 0.6 <= (x1 - x0 - 100)
                and len(lines) * size * 1.35 <= (y1 - y0 - 120)):
            break
    d.multiline_text((x0 + 50, y0 + 96), text, font=font(MONO, size),
                     fill=(225, 235, 245), spacing=int(size * 0.35))


def render_frame(path, seg, mouth):
    global BG
    if BG is None:
        BG = make_bg()
    img = BG.copy()
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 14], fill=(95, 180, 255))
    d.text((W / 2, 120), "PYTHON TIP", font=font(SANS, 72), fill=(255, 216, 74), anchor="mm")

    who = seg["who"]
    a_mood = seg["mood"]
    chars = [("A", 290), ("B", 790)]
    for c, cx in chars:
        speaking = (c == who)
        s = 0.64 if speaking else 0.56
        cy = 470 if speaking else 500
        draw_char(d, cx, cy, s, c, mouth if speaking else "closed",
                  a_mood if c == "A" else "happy")
        pill(d, cx, 740, NAME_A if c == "A" else NAME_B, speaking)

    if seg["code"]:
        draw_bubble(d, seg["text"], who, (60, 880, W - 60, 1270))
        draw_code(d, seg["code"], (60, 1320, W - 60, 1740))
    else:
        draw_bubble(d, seg["text"], who, (60, 900, W - 60, 1500))

    d.text((W / 2, 1840), HANDLE, font=font(SANS, 50), fill=(150, 160, 190), anchor="mm")
    img.save(path)


# ---------- building one reel ----------

def make_reel(items, n):
    work = os.path.join(OUT, f"work{n}")
    os.makedirs(work, exist_ok=True)
    segs = build_segments(items)

    wavs, entries = [], []
    for i, seg in enumerate(segs):
        wav = make_voice(seg["text"], seg["who"], os.path.join(work, f"v{i}"))
        wavs.append(wav)
        dur = wav_duration(wav)
        frames = {}
        for m in ("closed", "mid", "wide"):
            name = f"s{i}_{m}.png"
            render_frame(os.path.join(work, name), seg, m)
            frames[m] = name
        cycle = ["mid", "wide", "mid", "closed"]
        t, k = 0.0, 0
        while t < dur - 0.01:
            step = min(0.11, dur - t)
            entries.append((frames[cycle[k % 4]], step))
            t += step
            k += 1
        entries.append((frames["closed"], PAUSE))

    join_wavs(wavs, PAUSE, os.path.join(work, "audio.wav"))

    with open(os.path.join(work, "list.txt"), "w") as f:
        for name, dur in entries:
            f.write(f"file '{name}'\nduration {dur:.3f}\n")
        f.write(f"file '{entries[-1][0]}'\n")

    result = os.path.abspath(os.path.join(OUT, f"reel_{n:02d}.mp4"))
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", "list.txt", "-i", "audio.wav", "-vf", "format=yuv420p", "-r", "30",
         "-c:v", "libx264", "-c:a", "aac", "-shortest", result],
        check=True, cwd=work)
    print("Made", result)


def main():
    os.makedirs(OUT, exist_ok=True)
    for n, items in enumerate(parse_reels(), start=1):
        print(f"--- Reel {n}")
        make_reel(items, n)


if __name__ == "__main__":
    main()
