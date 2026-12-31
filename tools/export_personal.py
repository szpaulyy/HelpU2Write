"""Build a browser glyph atlas from approved single glyphs and licensed Long Cang."""
from argparse import ArgumentParser
import base64
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from itertools import chain
import json
from pathlib import Path

from PIL import Image, ImageFont

ROOT = Path(__file__).resolve().parents[4]
MOBILE = Path(__file__).resolve().parents[1] / "mobile"
BANK_SHA = "caa62801ed2c9376908b802ccc258e4e86b59a2b5821cd65bc22123cbe675fc0"
FONT_SHA = "e5bf2c3f24ef2327c6f136d8f73e2f9dfdf44896fdbeb35a9515f44777bb91bc"
OFL_SHA = "603546b7219a94bb59bf8294458194a5010119486354092b66a09a3fd61aeacc"
CELL = 48
COLUMNS = 32
CAPACITY = COLUMNS * COLUMNS


def verified(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Source checksum mismatch: {path.name}")
    return data


def person(root):
    folder = root / "data/p0-v05/glyphs"
    bank = json.loads(verified(folder / "bank.json", BANK_SHA))
    ledger = root / "data/p0-v04/intake/approved-50.json"
    approvals = {entry["id"]: entry for entry in json.loads(
        verified(ledger, bank["approved_ledger_sha256"]))["records"]}
    for entry in bank["samples"]:
        char = entry["label"]
        review = approvals[entry["id"]]
        attestation = review["attestation"]
        if (
            len(char) != 1 or not "\u3400" <= char <= "\u9fff"
            or entry["status"] != "usable" or entry["issue"] is not None
            or review["kind"] != "glyph" or review["reuse_reason"] is not None
            or review["label"] != char or review["source_sha256"] != entry["source_sha256"]
            or not all(attestation.get(key) == "pass" for key in ("author", "transcription", "fidelity"))
        ):
            raise ValueError("A glyph failed its author, reading or fidelity check")
        path = (folder / entry["file"]).resolve()
        if not path.is_relative_to((folder / "png").resolve()):
            raise ValueError("A glyph falls outside its approved crop directory")
        with Image.open(BytesIO(verified(path, entry["crop_sha256"]))) as image:
            alpha = image.convert("RGBA").getchannel("A")
        # Export isolated ink only. Ignore nearly transparent paper specks.
        ink = alpha.getbbox()
        if not ink:
            raise ValueError("Empty approved glyph")
        alpha = alpha.crop(ink)
        alpha.thumbnail((CELL - 4, CELL - 4), Image.Resampling.LANCZOS)
        scale = 19.5 / max(alpha.size)
        yield char, alpha, (alpha.width * scale, alpha.height * scale, 20.3), True


def long_cang(root):
    folder = root / "data/p0-v05/neural/assets/longcang"
    font = ImageFont.truetype(BytesIO(verified(folder / "LongCang-Regular.ttf", FONT_SHA)), 47)
    missing = font.getmask(chr(0x10ffff))
    notdef = (missing.size, bytes(missing))
    punctuation = "，。；：、！？「」『』《》【】“”‘’…—·"
    chars = chain(map(chr, range(0x3400, 0xA000)), punctuation)
    for char in chars:
        mask = font.getmask(char)
        if (mask.size, bytes(mask)) == notdef or not mask.getbbox():
            continue
        alpha = Image.frombytes("L", mask.size, bytes(mask))
        alpha = alpha.crop(alpha.getbbox())
        w, h = alpha.size
        alpha.thumbnail((CELL - 4, CELL - 4), Image.Resampling.LANCZOS)
        yield char, alpha, (w * .44, h * .44, 20.2), False


def png_uri(atlas):
    """Store compact indexed PNG whose palette is a single dark gel-ink color."""
    indexed = atlas.point([round(v * 31 / 255) for v in range(256)]).convert("P")
    indexed.putpalette([17, 17, 17] * 32)
    output = BytesIO()
    opacity = bytes(round(v * 255 / 31) for v in range(32))
    indexed.save(output, "PNG", transparency=opacity, optimize=True, bits=8)
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def build(root, output):
    pictures, glyphs, fallback = [], defaultdict(list), {}
    atlas = Image.new("L", (COLUMNS * CELL, COLUMNS * CELL))
    for index, (char, alpha, metrics, own) in enumerate(chain(person(root), long_cang(root))):
        position = index % CAPACITY
        x = position % COLUMNS * CELL + 2
        y = position // COLUMNS * CELL + 2
        atlas.paste(alpha, (x, y))
        w, h, baseline = metrics
        entry = [index // CAPACITY, x, y, *alpha.size, round(w, 2), round(h, 2), baseline]
        if own:
            glyphs[char].append(entry)
        else:
            fallback[char] = entry
        if position == CAPACITY - 1:
            pictures.append(png_uri(atlas))
            atlas = Image.new("L", atlas.size)
    if atlas.getbbox():
        pictures.append(png_uri(atlas.crop((0, 0, atlas.width, atlas.getbbox()[3] + 2))))
    if not glyphs or len(fallback) < 5000:
        raise ValueError("Incomplete handwriting glyph atlas")
    license_path = root / "data/p0-v05/neural/assets/longcang/OFL.txt"
    license_text = verified(license_path, OFL_SHA).decode("utf-8-sig")
    if "*/" in license_text:
        raise ValueError("Invalid OFL notice")
    encode = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    script = f"""/* HelpU2Write. Approved personal single glyphs under the author's authorization.
Some glyphs are rasterized from Long Cang. The font's original notice follows.

{license_text}
*/
window.PersonalInk = (() => {{
  const pictures = {encode(pictures)};
  const personal = {encode(glyphs)};
  const fallback = {encode(fallback)};
  const images = pictures.map((source) => {{
    const image = new Image();
    image.src = source;
    return image;
  }});
  function glyph(character, seed=0, usePersonal=true) {{
    const entries = usePersonal && personal[character];
    const row = entries ? entries[(seed >>> 0) % entries.length] : fallback[character];
    if (!row) return null;
    const [atlas,sx,sy,sw,sh,w,h,baseline] = row;
    const image = images[atlas];
    if (!image.naturalWidth) return null;
    return {{ w:w+2.1, lines:[], stamps:[{{ image,sx,sy,sw,sh,x:.7,y:baseline-h,w,h }}] }};
  }}
  const ready = Promise.all(images.map(image => image.decode().catch(() => null)));
  return {{glyph,ready,personalCount:{len(glyphs)},fallbackCount:{len(fallback)}}};
}})();
"""
    output.write_text(script, encoding="utf-8")
    return {
        "personal_characters": len(glyphs),
        "personal_samples": sum(map(len, glyphs.values())),
        "long_cang_characters": len(fallback),
        "long_cang_license": "SIL Open Font License 1.1",
        "atlas_pages": len(pictures),
        "bytes": output.stat().st_size,
    }


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--workspace", type=Path, default=ROOT)
    cli.add_argument("--output", type=Path, default=MOBILE / "personal.js")
    args = cli.parse_args()
    print(json.dumps(build(args.workspace, args.output), indent=2))
