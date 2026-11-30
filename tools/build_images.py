#!/usr/bin/env python3
"""
build_images.py — make web-ready responsive images for the site.

WHY
  Originals are 2-9 MB each. Browsers should get a few hundred KB instead.
  This script reads your ORIGINAL photographs and writes resized WebP copies
  (several widths per photo) into this site's images/ folder, plus
  data/image-manifest.js, which js/main.js uses to build srcset attributes.

WHAT IT PROCESSES
  Only images the site actually uses:
    - every  file: "..."  path in data/photos.js and data/activities.js
    - images/hero.jpg and images/about.jpg

USAGE
  python tools/build_images.py PATH_TO_ORIGINALS_ROOT

  PATH_TO_ORIGINALS_ROOT is a folder that contains an  images/  folder laid
  out exactly like the paths in the data files (e.g. images/portfolio/birds/
  birds-01.jpg). Keep this folder OUTSIDE the GitHub repo.
  If omitted, the site folder itself is used (originals must be in images/).

  Re-running is safe and fast: finished images are skipped, unless the
  original is newer. Use --force to rebuild everything.

REQUIRES
  Python 3.8+ and Pillow with WebP support:  pip install pillow

NOTES
  - Output names are lower-case with hyphens: "Tree walk 11 April 2026.jpeg"
    becomes images/activities/2026/tree-walk-11-april-2026-800.webp
  - Never upscales. Colour is converted to sRGB. Camera metadata (including
    GPS) is NOT copied into the web files.
  - data/photos.js and data/activities.js keep pointing at the original
    file names; the manifest maps them to the generated files.
"""
import io
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

SITE = Path(__file__).resolve().parent.parent

WIDTHS_DEFAULT = [600, 1400, 2400]
WIDTHS_ACTIVITY = [400, 800, 1600]
WIDTHS_HERO = [1200, 1800, 2800]
WIDTHS_ABOUT = [600, 1000, 1400]
EXTRA_FILES = ["images/hero.jpg", "images/about.jpg"]

QUALITY_PHOTO = 82
QUALITY_POSTER = 86
WEBP_METHOD = 4


def widths_for(rel):
    if rel.endswith("images/hero.jpg"):
        return WIDTHS_HERO
    if rel.endswith("images/about.jpg"):
        return WIDTHS_ABOUT
    if rel.startswith("images/activities/"):
        return WIDTHS_ACTIVITY
    return WIDTHS_DEFAULT


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "image"


def base_for(rel):
    p = Path(rel)
    return (p.parent / slug(p.stem)).as_posix()


def choose_widths(targets, src_w):
    kept = [t for t in targets if t <= src_w]
    if not kept:
        return [src_w]
    if src_w < targets[-1] and src_w > kept[-1] * 1.15:
        kept.append(src_w)
    return kept


def oriented_size(im):
    w, h = im.size
    if im.getexif().get(0x0112) in (5, 6, 7, 8):
        w, h = h, w
    return w, h


def referenced_files():
    files = []
    for name in ("photos.js", "activities.js"):
        f = SITE / "data" / name
        if f.exists():
            text = f.read_text(encoding="utf-8")
            files += re.findall(r'file:\s*"([^"]+)"', text)
    files += EXTRA_FILES
    seen, out = set(), []
    for f in files:
        if f not in seen:
            seen.add(f)
            out.append(f)
    return out


def process(args):
    rel, src_path, force = args
    src_path = Path(src_path)
    im = Image.open(src_path)
    ow, oh = oriented_size(im)
    widths = choose_widths(widths_for(rel), ow)
    base = base_for(rel)
    outs = [SITE / f"{base}-{w}.webp" for w in widths]
    entry = {"b": base, "w": widths, "a": [ow, oh]}
    if (not force and all(o.exists() and o.stat().st_mtime >= src_path.stat().st_mtime for o in outs)):
        return rel, entry, "skipped"

    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
    im = im.convert("RGBA" if has_alpha else "RGB")
    if icc and not has_alpha:
        try:
            src_prof = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            dst_prof = ImageCms.createProfile("sRGB")
            im = ImageCms.profileToProfile(im, src_prof, dst_prof, outputMode="RGB")
        except Exception:
            pass

    quality = QUALITY_POSTER if rel.startswith("images/activities/") else QUALITY_PHOTO
    for w, out in zip(widths, outs):
        h = round(oh * w / ow)
        img = im if w == ow else im.resize((w, h), Image.LANCZOS, reducing_gap=3.0)
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out, "WEBP", quality=quality, method=WEBP_METHOD)
    return rel, entry, "built"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    budget = None
    for a in sys.argv[1:]:
        if a.startswith("--budget="):
            budget = float(a.split("=", 1)[1])
    root = Path(args[0]).resolve() if args else SITE
    if not (root / "images").is_dir():
        sys.exit(f"No images/ folder found in {root}")

    manifest_path = SITE / "data" / "image-manifest.js"
    manifest = {}
    if manifest_path.exists():
        m = re.search(r"window\.imageManifest\s*=\s*(\{.*\});", manifest_path.read_text(encoding="utf-8"), re.S)
        if m:
            try:
                manifest = json.loads(m.group(1))
            except ValueError:
                manifest = {}

    jobs, missing = [], []
    for rel in referenced_files():
        src = root / rel
        if src.exists():
            jobs.append((rel, str(src), force))
        else:
            missing.append(rel)

    started = time.time()
    done = built = 0
    pending = list(jobs)
    workers = max(1, (os.cpu_count() or 2))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        while pending:
            if budget and time.time() - started > budget:
                break
            chunk, pending = pending[:workers], pending[workers:]
            for rel, entry, status in pool.map(process, chunk):
                manifest[rel] = entry
                done += 1
                built += status == "built"
                print(f"  {status:8} {rel}")

    ordered = {k: manifest[k] for k in sorted(manifest)}
    manifest_path.write_text(
        "/* GENERATED by tools/build_images.py - do not edit by hand. */\n"
        "window.imageManifest = " + json.dumps(ordered, indent=1) + ";\n",
        encoding="utf-8",
    )

    total = sum(f.stat().st_size for f in (SITE / "images").rglob("*") if f.is_file())
    print(f"\n{done} images checked ({built} built, {done - built} up to date) in {time.time() - started:.0f}s")
    print(f"images/ folder size: {total / 1e6:.1f} MB")
    if pending:
        print(f"STOPPED EARLY by --budget: {len(pending)} images left. Run the script again to continue.")
    if missing:
        print("\nReferenced in data files but not found in the originals folder:")
        for rel in missing:
            print("  -", rel)


if __name__ == "__main__":
    main()
