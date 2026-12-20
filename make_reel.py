import asyncio
import os
import subprocess
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
OUT = "out"
HANDLE = "@pythonin30"
FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def get_font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def read_scripts():
    if not os.path.exists("scripts.txt"):
        sys.exit("scripts.txt not found. Create it and add one script per line.")
    with open("scripts.txt", encoding="utf-8") as f:
        lines = [l.strip() for l in f if l.strip()]
    if not lines:
        sys.exit("scripts.txt is empty. Add at least one script line.")
    return lines


def voice_edge(text, path):
    import edge_tts

    async def go():
        await edge_tts.Communicate(text, "en-IN-NeerjaNeural").save(path)

    asyncio.run(go())
    if not os.path.exists(path) or os.path.getsize(path) < 1000:
        raise RuntimeError("edge-tts made an empty file")


def voice_espeak(text, path):
    subprocess.run(["espeak-ng", "-s", "150", "-w", path, text], check=True)


def make_voice(text, base):
    try:
        path = base + ".mp3"
        voice_edge(text, path)
        print("Voice: edge-tts")
        return path
    except Exception as e:
        print("edge-tts failed, using espeak-ng instead:", e)
        path = base + ".wav"
        voice_espeak(text, path)
        print("Voice: espeak-ng")
        return path


def get_duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path]
    )
    return float(out.decode().strip())


def draw_frame(chunk, path):
    img = Image.new("RGB", (W, H), (20, 24, 40))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 14], fill=(95, 180, 255))
    d.text((W / 2, 260), "PYTHON TIP", font=get_font(80),
           fill=(255, 216, 74), anchor="mm")
    d.multiline_text((W / 2, H / 2), textwrap.fill(chunk, 16),
                     font=get_font(100), fill="white",
                     anchor="mm", align="center", spacing=20)
    d.text((W / 2, H - 220), HANDLE, font=get_font(54),
           fill=(150, 160, 190), anchor="mm")
    img.save(path)


def make_reel(text, n):
    work = os.path.join(OUT, f"work{n}")
    os.makedirs(work, exist_ok=True)

    voice = make_voice(text, os.path.join(work, "voice"))
    dur = get_duration(voice)

    words = text.split()
    chunks = [" ".join(words[i:i + 4]) for i in range(0, len(words), 4)]
    per = max(dur / len(chunks), 0.3)

    entries = []
    for i, c in enumerate(chunks):
        frame = f"f{i}.png"
        draw_frame(c, os.path.join(work, frame))
        entries.append(f"file '{frame}'\nduration {per:.3f}")
    entries.append(f"file 'f{len(chunks) - 1}.png'")
    with open(os.path.join(work, "list.txt"), "w") as f:
        f.write("\n".join(entries))

    result = os.path.join(OUT, f"reel_{n:02d}.mp4")
    voice_abs = os.path.abspath(voice)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", "list.txt",
         "-i", voice_abs,
         "-vf", "format=yuv420p", "-r", "30",
         "-c:v", "libx264", "-c:a", "aac", "-shortest",
         os.path.abspath(result)],
        check=True, cwd=work,
    )
    print("Made", result)


def main():
    os.makedirs(OUT, exist_ok=True)
    scripts = read_scripts()
    for n, text in enumerate(scripts, start=1):
        print(f"--- Reel {n}: {text[:50]}")
        make_reel(text, n)


if __name__ == "__main__":
    main()
