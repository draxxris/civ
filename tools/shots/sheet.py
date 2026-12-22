"""Tile a set of PNGs into a contact sheet (replaces raw ImageMagick montage/convert calls).

Usage (via mise):
  mise run shot:sheet -- --out /var/tmp/ariel/sheet.png [--cols 4] [--width 480] [--label] img1.png img2.png ...
  mise run shot:sheet -- --out /var/tmp/ariel/sheet.png /var/tmp/ariel/shots/
"""
import argparse
import math
from pathlib import Path
from PIL import Image, ImageDraw


def collect_images(inputs: list[str]) -> list[Path]:
    paths: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            paths.extend(sorted(p.glob("*.png")))
        elif p.exists():
            paths.append(p)
    return paths


def main() -> None:
    p = argparse.ArgumentParser(description="Build a contact sheet from PNG screenshots.")
    p.add_argument("inputs", nargs="+", help="PNG files or directories containing PNG files.")
    p.add_argument("--out", required=True, help="Output PNG path.")
    p.add_argument("--cols", type=int, default=0, help="Columns (default: auto).")
    p.add_argument("--width", type=int, default=0, help="Resize each tile to this width (preserving aspect).")
    p.add_argument("--pad", type=int, default=8, help="Padding in pixels between tiles (default: 8).")
    p.add_argument("--label", action="store_true", help="Draw each file's stem above its tile.")
    args = p.parse_args()

    files = collect_images(args.inputs)
    if not files:
        raise SystemExit("shot:sheet: no PNG files found.")

    cols = args.cols or min(len(files), max(1, math.ceil(math.sqrt(len(files)))))
    rows = math.ceil(len(files) / cols)
    label_h = 20 if args.label else 0

    thumbs: list[tuple[str, Image.Image]] = []
    for f in files:
        im = Image.open(f).convert("RGB")
        if args.width and im.width != args.width:
            h = max(1, round(im.height * args.width / im.width))
            im = im.resize((args.width, h), Image.Resampling.LANCZOS)
        thumbs.append((f.stem, im))

    cell_w = max(im.width for _, im in thumbs)
    cell_h = max(im.height for _, im in thumbs) + label_h
    pad = args.pad
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = rows * cell_h + (rows + 1) * pad

    sheet = Image.new("RGB", (sheet_w, sheet_h), (28, 28, 30))
    draw = ImageDraw.Draw(sheet) if args.label else None

    for idx, (name, im) in enumerate(thumbs):
        r, c = divmod(idx, cols)
        x = pad + c * (cell_w + pad)
        y = pad + r * (cell_h + pad)
        if draw is not None:
            draw.text((x + 2, y + 2), name, fill=(230, 230, 230))
        sheet.paste(im, (x, y + label_h))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"sheet {out}: {sheet_w}x{sheet_h} ({len(thumbs)} tiles, {cols}x{rows})")


if __name__ == "__main__":
    main()
