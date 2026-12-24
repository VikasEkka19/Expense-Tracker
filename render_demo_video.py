"""Render a short demo animated video (frames drawn with Pillow, encoded with ffmpeg).

Usage:
    PYTHONPATH=/tmp/video-pylibs python3 render_demo_video.py [output.mp4]
"""

import math
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1280, 720
FPS = 30
DURATION = 6.0  # seconds
TOTAL_FRAMES = int(FPS * DURATION)
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(size: int, bold: bool = True):
    try:
        return ImageFont.truetype(FONT_BOLD if bold else FONT_REGULAR, size)
    except OSError:
        return ImageFont.load_default()


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def ease_out_back(t: float) -> float:
    t = clamp01(t)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def make_background() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(img)
    top = (27, 24, 64)       # deep indigo
    bottom = (13, 84, 96)    # teal
    for y in range(HEIGHT):
        t = y / max(HEIGHT - 1, 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        draw.line([(0, y), (WIDTH, y)], fill=color)
    return img


def draw_centered_text(base: Image.Image, text: str, y: int, size: int,
                       color, alpha: int = 255, bold: bool = True):
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    f = font(size, bold)
    bbox = draw.textbbox((0, 0), text, font=f)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    x = (WIDTH - w) // 2 - bbox[0]
    draw.text((x, y - bbox[1]), text, font=f, fill=(*color, alpha))
    base.alpha_composite(overlay)
    return h


def fade_in(t: float, start: float, span: float = 0.5) -> int:
    return int(255 * clamp01((t - start) / span))


# Deterministic confetti for the end scene: (x, y-offset, speed, size, color, sway)
rng = random.Random(42)
CONFETTI = [
    (rng.uniform(0, WIDTH), rng.uniform(-240, 420), rng.uniform(140, 300),
     rng.uniform(8, 18), rng.choice([(255, 209, 102), (255, 107, 107), (78, 205, 196),
                                     (199, 125, 255), (255, 255, 255)]),
     rng.uniform(0, 6.28))
    for _ in range(90)
]
# Soft background bubbles: (x, y, radius, speed, phase)
BUBBLES = [
    (140, 150, 46, 14, 0.0), (1080, 120, 64, 10, 2.1), (980, 560, 38, 18, 4.0),
    (220, 600, 54, 12, 1.2), (640, 90, 26, 22, 3.3), (1150, 380, 30, 16, 5.0),
]


def render_frame(t: float, background: Image.Image) -> Image.Image:
    img = background.convert("RGBA")
    draw = ImageDraw.Draw(img)

    # Drifting soft bubbles (drawn on an overlay so the alpha blends properly)
    bubble_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    bubble_draw = ImageDraw.Draw(bubble_layer)
    for x, y, r, speed, phase in BUBBLES:
        yy = y + 18 * math.sin(phase + t * (speed / 18.0))
        xx = x + 12 * math.cos(phase + t * 0.4)
        bubble_draw.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, 255, 255, 30))
    img.alpha_composite(bubble_layer)
    draw = ImageDraw.Draw(img)

    if t < 2.0:
        # Scene 1: big title pops in, subtitle fades in, bouncing ball below
        pop = ease_out_back(t / 0.7)
        size = max(12, int(12 + 108 * pop))
        draw_centered_text(img, "Hello!", 215, size, (255, 255, 255), fade_in(t, 0.0, 0.3))
        draw_centered_text(img, "This is an animated video", 385, 40,
                           (160, 240, 230), fade_in(t, 0.6), bold=False)
        bounce = abs(math.sin(t * 4.2)) * -110
        cx, cy, r = 640, 560 + bounce, 34
        shadow_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        ImageDraw.Draw(shadow_layer).ellipse([cx - 70, 632, cx + 70, 648], fill=(0, 0, 0, 80))
        img.alpha_composite(shadow_layer)
        draw = ImageDraw.Draw(img)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 107, 107, 255))

    elif t < 4.0:
        # Scene 2: shapes move in with the message
        local = t - 2.0
        draw_centered_text(img, "I can create animations", 170,
                           max(12, int(60 * ease_out_back(local / 0.6))), (255, 255, 255),
                           fade_in(local, 0.0, 0.3))
        draw_centered_text(img, "Moving shapes  •  Text  •  Colour", 270, 34,
                           (160, 240, 230), fade_in(local, 0.5), bold=False)
        # Three shapes travelling left -> right, bobbing at different rates
        for i, (color, phase) in enumerate([((255, 209, 102, 255), 0.0),
                                            ((78, 205, 196, 255), 2.1),
                                            ((199, 125, 255, 255), 4.2)]):
            cx = 180 + (WIDTH - 360) * clamp01(local / 1.8) + (i - 1) * 150
            cy = 470 + 55 * math.sin(local * 3 + phase)
            if i == 0:
                draw.ellipse([cx - 38, cy - 38, cx + 38, cy + 38], fill=color)
            elif i == 1:
                draw.rectangle([cx - 36, cy - 36, cx + 36, cy + 36], fill=color)
            else:
                draw.polygon([(cx, cy - 44), (cx - 40, cy + 34), (cx + 40, cy + 34)], fill=color)

    else:
        # Scene 3: end card with falling confetti
        local = t - 4.0
        for x, y_off, speed, size_c, color, sway in CONFETTI:
            yy = y_off + speed * local
            if yy > HEIGHT + 20:
                yy -= HEIGHT + 40
            xx = x + 16 * math.sin(sway + local * 3)
            draw.rectangle([xx - size_c / 2, yy - size_c / 3, xx + size_c / 2, yy + size_c / 3],
                           fill=(*color, 230))
        draw_centered_text(img, "Made for you", 245,
                           max(12, int(84 * ease_out_back(local / 0.6))), (255, 255, 255),
                           fade_in(local, 0.0, 0.3))
        draw_centered_text(img, "Now tell me your idea for a video", 370, 38,
                           (160, 240, 230), fade_in(local, 0.5), bold=False)

    # Progress bar
    draw.rectangle([80, HEIGHT - 36, WIDTH - 80, HEIGHT - 28], fill=(255, 255, 255, 70))
    draw.rectangle([80, HEIGHT - 36, 80 + (WIDTH - 160) * (t / DURATION), HEIGHT - 28],
                   fill=(255, 209, 102, 255))
    return img.convert("RGB")


def main():
    output = Path(sys.argv[1] if len(sys.argv) > 1 else "demo-animated-video.mp4")
    output.parent.mkdir(parents=True, exist_ok=True)
    background = make_background()
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(output)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None
    for i in range(TOTAL_FRAMES):
        frame = render_frame(i / FPS, background)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed with exit code {proc.returncode}")
    print(f"Wrote {output} ({TOTAL_FRAMES} frames, {DURATION:.0f}s, {FPS}fps)")


if __name__ == "__main__":
    main()
