"""Convert the source photos in images/ into compressed WebP files in assets/img/.

Photos are cropped to the aspect ratio of the slot they fill on the page, so the
browser never has to crop them. Diagrams and drawings keep their own shape and
are letterboxed on white by the CSS instead. EXIF data (including GPS) is dropped.
Animated GIFs become animated WebP files (far smaller, still looping).

Each image also gets a JPEG copy in assets/img/print/. When the page is printed
(Ctrl+P / Save as PDF), main.js swaps those in: Chrome embeds WebP in a PDF as
uncompressed PNG (a 16 MB file), but passes JPEG through as-is (a few MB).

Run from the repo root:  python scripts/make_images.py
"""
from pathlib import Path

from PIL import Image, ImageOps

SRC = Path("images")
OUT = Path("assets/img")
PRINT_OUT = OUT / "print"
PRINT_MAX_W = 1000  # ~250 dpi at the widest print slot

# output name: (source file, aspect ratio or None to keep shape, max width, vertical focus 0..1)
IMAGES = {
    "headshot":         ("Headshot.jpg", 4 / 5, 800, 0.5),
    "logo-miele":       ("Miele Logo.webp", 1, 160, 0.5),
    "logo-anthology":   ("Anthology Biotechnologies Logo.jpg", 1, 160, 0.5),
    "logo-santander":   ("SantanderLogo.jpg", 1, 160, 0.5),
    "sant-occupancy":   ("Office Workspace Detection.png", None, 1200, 0.5),
    "sant-dataflow":    ("Dataflow Diagram.png", None, 1200, 0.5),
    "miele-sql":        ("Miele SQL Database Design.png", None, 1600, 0.5),
    "anth-gantry":      ("Fluorescence Gantry System- Anthology.jpg", 4 / 3, 900, 0.4),
    "anth-depositing":  ("Microfluidics Depositing Hardware - Anthology.jpg", 4 / 3, 900, 0.6),
    "gait-exploded":    ("GaitKeeper Exploded Drawing.jpg", None, 1200, 0.5),
    "gait-schematic":   ("GaitKeeper Schematic.png", None, 1600, 0.5),
    "gait-board":       ("GaitKeeper3.png", 16 / 9, 1200, 0.5),
    "riscv-fpga":       ("FPGA Board Testing - RISCV.jpg", 16 / 9, 1200, 0.5),
    "riscv-datapath":   ("RISCV Datapath.png", None, 1200, 0.5),
    "fluid-density":    ("Density picture.png", 16 / 9, 1200, 0.5),
    "ner-car":          ("Me in the car - NER.jpg", 3 / 2, 1200, 0.85),
    "ner-track":        ("IMG_9771.jpg", 1, 800, 0.75),
    "ner-flex-pcb":     ("FlexPCB Manufacturing - NER.jpg", 1, 800, 0.5),
    "hv-front":         ("HV Plate Front.jpg", 16 / 9, 1200, 0.58),
    "hv-back":          ("HV Plate Back.jpg", 4 / 3, 900, 0.5),
    "hv-schematic":     ("HV Plate Schematic.png", None, 1600, 0.5),
    "bms-flex-27a":     ("Flex PCB 27A.png", 16 / 9, 1200, 0.5),
}

# Optional (left, top, right, bottom) crop applied before anything else, e.g. to cut app chrome out of screenshots
PRE_CROP = {
    "sant-occupancy":   (500, 170, 1420, 790),
    "sant-dataflow":    (20, 55, 985, 588),
}

# Degrees to rotate clockwise after EXIF orientation is applied
ROTATE = {
    "hv-front": 270,
    "hv-back": 270,
}

# Pad with this color out to the target ratio instead of cropping (for renders on a flat background)
PAD = {
    "bms-flex-27a": (200, 200, 200),
    "gait-board": (200, 200, 200),
}


def pad_to(im, ratio, color):
    w, h = im.size
    if w / h < ratio:
        size = (round(h * ratio), h)
    else:
        size = (w, round(w / ratio))
    out = Image.new(im.mode, size, color if im.mode == "RGB" else color + (255,))
    out.paste(im, ((size[0] - w) // 2, (size[1] - h) // 2))
    return out


def crop_to(im, ratio, focus_y):
    w, h = im.size
    if w / h > ratio:
        cw, ch = round(h * ratio), h
    else:
        cw, ch = w, round(w / ratio)
    x = (w - cw) // 2
    y = round((h - ch) * focus_y)
    return im.crop((x, y, x + cw, y + ch))


def save_animated(im, ratio, max_w, focus_y, dest):
    frames, durations = [], []
    for i in range(im.n_frames):
        im.seek(i)
        f = im.convert("RGB")
        if ratio:
            f = crop_to(f, ratio, focus_y)
        if f.width > max_w:
            f = f.resize((max_w, round(f.height * max_w / f.width)), Image.LANCZOS)
        frames.append(f)
        durations.append(im.info.get("duration", 100))
    frames[0].save(dest, "WEBP", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, quality=70, method=6)
    return frames[0]


def save_print_copy(im, name):
    """JPEG for the printed/PDF version of the page (flattened on white)."""
    if im.mode != "RGB":
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.getchannel("A") if "A" in im.getbands() else None)
        im = bg
    if im.width > PRINT_MAX_W:
        im = im.resize((PRINT_MAX_W, round(im.height * PRINT_MAX_W / im.width)), Image.LANCZOS)
    dest = PRINT_OUT / f"{name}.jpg"
    im.save(dest, "JPEG", quality=82, optimize=True, progressive=True)
    return dest


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    PRINT_OUT.mkdir(parents=True, exist_ok=True)
    for name, (src, ratio, max_w, focus_y) in IMAGES.items():
        dest = OUT / f"{name}.webp"
        im = Image.open(SRC / src)
        if getattr(im, "is_animated", False):
            first = save_animated(im, ratio, max_w, focus_y, dest)
            save_print_copy(first, name)
            print(f"{dest}  {first.width}x{first.height}  {im.n_frames} frames  {dest.stat().st_size // 1024} KB")
            continue
        im = ImageOps.exif_transpose(im)
        if name in ROTATE:
            im = im.rotate(-ROTATE[name], expand=True)
        if name in PRE_CROP:
            im = im.crop(PRE_CROP[name])
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        if ratio and name in PAD:
            im = pad_to(im, ratio, PAD[name])
        elif ratio:
            im = crop_to(im, ratio, focus_y)
        if im.width > max_w:
            im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
        im.save(dest, "WEBP", quality=80, method=6)
        pdest = save_print_copy(im, name)
        print(f"{dest}  {im.width}x{im.height}  {dest.stat().st_size // 1024} KB  (print {pdest.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
