"""Extract normalized PDF character boxes with the existing local PDFium."""
import argparse
import ctypes
from contextlib import closing
import json
from pathlib import Path
import pypdfium2
import pypdfium2.raw as native

# Microsoft Symbol stores these glyphs in a private encoding.
SYMBOL = {"\uf0a3": "≤", "\uf0b3": "≥", "\uf0b9": "≠", "\uf0b0": "°",
          "\uf0b4": "×", "\uf0b8": "÷", "\uf0c6": "∅", "\uf0c7": "∩",
          "\uf0c8": "∪", "\uf0ce": "∈", "\uf0cf": "∉", "\uf0d7": "·",
          "\uf0b1": "±", "\uf03e": ">", "\uf03c": "<", "\uf07b": "{",
          "\uf07d": "}", "\uf0a5": "∞", "\uf0bc": "…", "\uf0e1": "〈",
          "\uf0f1": "〉", "\uf0d6": "√", "\uf061":"α", "\uf062":"β",
          "\uf077":"ω", "\uf064":"δ", "\uf068":"θ", "\uf06c":"λ",
          "\uf0ec":"[", "\uf0ee":"", "\uf0eb":"", "\uf0f9":"]",
          "\uf0fa":"", "\uf0fb":""}

def extract_pdf(path):
    with pypdfium2.PdfDocument(path) as pdf:
        for number in range(len(pdf)):
            with closing(pdf[number]) as page, closing(page.get_textpage()) as text:
                w, h = page.get_size()
                result = []
                for i in range(text.count_chars()):
                    c = text.get_text_range(i, 1)
                    if len(c) != 1 or not c.strip():
                        continue
                    l, b, r, t = text.get_charbox(i)
                    if not (0 <= l <= r <= w and 0 <= b <= t <= h and r-l > .1 and t-b > .1):
                        continue
                    font = ctypes.create_string_buffer(128)
                    native.FPDFText_GetFontInfo(text.raw, i, font, len(font), None)
                    family = font.value.decode("ascii", "replace")
                    if "Symbol" in family:
                        c = SYMBOL.get(c, c)
                    size = native.FPDFText_GetFontSize(text.raw, i)/h
                    result.append([c, *[round(v, 6) for v in (l/w, 1-t/h, r/w, 1-b/h, size)]])
                yield result

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=Path)
    ap.add_argument("prefix", type=Path)
    opts = ap.parse_args()
    for n, glyphs in enumerate(extract_pdf(opts.pdf), 1):
        path = opts.prefix.with_name(f"{opts.prefix.name}-{n}.json")
        path.write_text(json.dumps(glyphs, ensure_ascii=False, separators=(",", ":")), "utf8")


