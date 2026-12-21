"""Create a 1280x720 Hindi horror episode thumbnail from the first generated scene."""
import json
import pathlib
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

ROOT = pathlib.Path(__file__).resolve().parents[1]

def load_font(size):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if pathlib.Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                pass
    return ImageFont.load_default()

def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    out = ROOT / config.get("output_dir", "output")
    visuals = ROOT / config.get("visuals_dir", "output/visuals")
    story = json.loads((out / "story.json").read_text(encoding="utf-8"))
    scenes = sorted(visuals.glob("scene_*.png"))
    if not scenes:
        raise SystemExit("Cannot create thumbnail: no generated scene images.")
    image = Image.open(scenes[0]).convert("RGB")
    image = ImageEnhance.Contrast(image).enhance(1.18)
    image = ImageEnhance.Color(image).enhance(0.82)
    image = image.resize((1280, 720), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    pixels = overlay.load()
    for x in range(1280):
        alpha = int(205 * max(0, 1 - x / 1050))
        for y in range(720):
            pixels[x, y] = (4, 5, 10, alpha)
    image = Image.alpha_composite(image.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(image)
    title = str(story.get("title") or "एक डरावनी कहानी").strip()
    # Keep the headline compact and readable on mobile.
    font = load_font(int(config.get("thumbnail_font_size", 76)))
    words = title.split()
    lines, current = [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=font, stroke_width=2)[2] <= 720:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    lines = lines[:3]
    y = 235 if len(lines) == 1 else 190
    draw.rounded_rectangle((58, 78, 420, 136), radius=12, fill=(150, 12, 18, 235))
    tag_font = load_font(26)
    draw.text((78, 89), "HORROR GPAY", font=tag_font, fill=(255, 255, 255, 255))
    for line in lines:
        draw.text((62, y), line, font=font, fill=(255, 255, 255, 255),
                  stroke_width=4, stroke_fill=(0, 0, 0, 230))
        y += int(font.size * 1.18)
    draw.text((64, 635), "एक नई हिंदी हॉरर कहानी", font=load_font(30),
              fill=(255, 218, 180, 255), stroke_width=2, stroke_fill=(0, 0, 0, 220))
    destination = out / config.get("thumbnail_file", "thumbnail.jpg")
    rgb = image.convert("RGB")
    # Use JPEG and progressively reduce quality to stay below the conservative
    # 2 MB YouTube API upload ceiling, leaving a little safety margin.
    max_bytes = int(config.get("thumbnail_max_bytes", 1_900_000))
    quality = int(config.get("thumbnail_jpeg_quality", 90))
    while quality >= 55:
        rgb.save(destination, format="JPEG", quality=quality, optimize=True, progressive=True, subsampling=1)
        if destination.stat().st_size <= max_bytes:
            break
        quality -= 5
    if destination.stat().st_size > max_bytes:
        destination.unlink(missing_ok=True)
        raise SystemExit(f"Thumbnail exceeds configured limit of {max_bytes} bytes even at low JPEG quality.")
    check = Image.open(destination)
    if check.size != (1280, 720) or check.format != "JPEG":
        raise SystemExit(f"Thumbnail validation failed: format={check.format}, size={check.size}")
    print(f"Thumbnail ready: {destination}; {check.width}x{check.height}; JPEG; {destination.stat().st_size} bytes; quality={quality}")

if __name__ == "__main__":
    main()
