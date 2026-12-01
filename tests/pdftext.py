"""Read back the text and page count of the PDFs fpdf2 writes, with the standard library only.

fpdf2 draws Unicode TrueType text as literal strings of 2-byte glyph ids under a Type0 font, and gives each
font a ToUnicode CMap. This follows the content stream's `/Fn size Tf` switches and maps each `(...) Tj` string
through that font's CMap, so tests can check the words actually on the page, not just a "%PDF" header.
"""

import re
import zlib

_OBJ = re.compile(rb"(\d+) 0 obj(.*?)endobj", re.DOTALL)
_STREAM = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
_ESCAPES = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12, ord("("): 40, ord(")"): 41, ord("\\"): 92}


def _objects(data):
    objects = {}
    for num, body in _OBJ.findall(data):
        stream = _STREAM.search(body)
        raw = stream.group(1) if stream else None
        if raw is not None and b"/FlateDecode" in body[: stream.start()]:
            raw = zlib.decompress(raw)
        objects[int(num)] = (body, raw)
    return objects


def _cmap(raw):
    mapping = {}
    for src, dst in re.findall(rb"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]+)>", raw.split(b"beginbfchar", 1)[-1]):
        mapping[int(src, 16)] = bytes.fromhex(dst.decode()).decode("utf-16-be")
    for lo, hi, start in re.findall(rb"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]+)>", raw.split(b"beginbfrange", 1)[-1] if b"beginbfrange" in raw else b""):
        for i, gid in enumerate(range(int(lo, 16), int(hi, 16) + 1)):
            mapping[gid] = chr(int(start, 16) + i)
    return mapping


def _literal(stream, i):
    """Parse a PDF literal string starting after '(' at index i; return (bytes, index after ')')."""
    out, depth = bytearray(), 1
    while True:
        c = stream[i]
        if c == 92:  # backslash
            nxt = stream[i + 1]
            if 48 <= nxt <= 55:  # up to three octal digits
                j = i + 1
                while j < i + 4 and 48 <= stream[j] <= 55:
                    j += 1
                out.append(int(stream[i + 1:j], 8) & 0xFF)
                i = j
                continue
            if nxt in (10, 13):  # line continuation
                i += 2
                continue
            out.append(_ESCAPES.get(nxt, nxt))
            i += 2
            continue
        if c == 40:
            depth += 1
        elif c == 41:
            depth -= 1
            if depth == 0:
                return bytes(out), i + 1
        out.append(c)
        i += 1


def pdf_text(data):
    """(page count, [each drawn text run, in drawing order])."""
    pages, sized = pdf_sized_text(data)
    return pages, [text for _, text in sized]


def pdf_sized_text(data):
    """(page count, [(font size in points, text run), in drawing order])."""
    objects = _objects(data)
    pages = [body for body, _ in objects.values() if re.search(rb"/Type /Page\b(?!s)", body)]
    fonts = {}
    for body, _ in objects.values():
        for name, ref in re.findall(rb"/(F\d+) (\d+) 0 R", body):
            font_body = objects[int(ref)][0]
            to_unicode = re.search(rb"/ToUnicode (\d+) 0 R", font_body)
            if to_unicode:
                fonts[name.decode()] = _cmap(objects[int(to_unicode.group(1))][1])
    runs = []  # (size, text)
    for page in pages:
        contents = re.search(rb"/Contents (\d+) 0 R", page)
        stream = objects[int(contents.group(1))][1]
        font, size, i = None, None, 0
        while i < len(stream):
            m = re.compile(rb"/(F\d+) ([\d.]+) Tf|\(").search(stream, i)
            if not m:
                break
            if m.group(0) != b"(":
                font, size = fonts[m.group(1).decode()], float(m.group(2))
                i = m.end()
                continue
            raw, i = _literal(stream, m.end())
            runs.append((size, "".join(font[int.from_bytes(raw[k:k + 2], "big")] for k in range(0, len(raw), 2))))
    return len(pages), runs
