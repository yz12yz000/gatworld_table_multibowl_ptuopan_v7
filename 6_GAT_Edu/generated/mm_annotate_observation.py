"""Draw previously reported pixel estimates; no detection or model calls."""

from pathlib import Path

from PIL import Image, ImageDraw


def main():
    directory = Path(__file__).resolve().parent
    source = directory / "mm_yellow_block_rgb.png"
    destination = directory / "mm_yellow_block_annotated.png"
    with Image.open(source) as original:
        image = original.convert("RGB")
    draw = ImageDraw.Draw(image)
    bbox = (265, 332, 385, 414)
    cx, cy = 325, 373
    draw.rectangle(bbox, outline="#ff2020", width=3)
    draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill="#00ffff", outline="black", width=1)
    draw.line((cx - 10, cy, cx + 10, cy), fill="black", width=1)
    draw.line((cx, cy - 10, cx, cy + 10), fill="black", width=1)
    for position, text, color in (
        ((265, 311), "bbox: (265,332)-(385,414)", "#ff7070"),
        ((265, 423), "center: (325,373)", "#00ffff"),
    ):
        left, top, right, bottom = draw.textbbox(position, text)
        draw.rectangle((left - 3, top - 3, right + 3, bottom + 3), fill="black")
        draw.text(position, text, fill=color)
    image.save(destination)
    print(destination)


if __name__ == "__main__":
    main()
