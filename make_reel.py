import subprocess, textwrap, os
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

text = next(l.strip() for l in open("scripts.txt") if l.strip())
os.makedirs("out", exist_ok=True)

subprocess.run(["edge-tts", "--voice", "en-IN-NeerjaNeural",
                "--text", text, "--write-media", "out/voice.mp3"], check=True)

dur = float(subprocess.check_output(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
     "-of", "csv=p=0", "out/voice.mp3"]))

words = text.split()
chunks = [" ".join(words[i:i+4]) for i in range(0, len(words), 4)]
per = dur / len(chunks)

font = ImageFont.truetype(FONT, 90)
lines = []
for i, c in enumerate(chunks):
    img = Image.new("RGB", (W, H), (20, 24, 40))
    d = ImageDraw.Draw(img)
    d.multiline_text((W / 2, H / 2 - 150), textwrap.fill(c, 16),
                     font=font, fill="white", anchor="ma", align="center")
    img.save(f"out/f{i}.png")
    lines.append(f"file 'f{i}.png'\nduration {per:.3f}")
lines.append(f"file 'f{len(chunks)-1}.png'")
open("out/list.txt", "w").write("\n".join(lines))

subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0",
                "-i", "out/list.txt", "-i", "out/voice.mp3",
                "-vf", "format=yuv420p", "-r", "30",
                "-c:v", "libx264", "-c:a", "aac", "-shortest",
                "out/reel.mp4"], check=True)
