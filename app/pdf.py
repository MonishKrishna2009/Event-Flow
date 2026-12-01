"""Certificate PDFs, built on demand with fpdf2 and the bundled DejaVu fonts. Nothing is written to disk.

The layout measures every line: names shrink to fit, long titles wrap, and anything that would still run past
the bottom border raises instead of being drawn off the page. Characters the font cannot draw, and scripts that
need shaping fpdf2 does not do here (right-to-left and Indic), raise UnsupportedCharacters instead of turning into
blank boxes.
"""

from functools import cache
from pathlib import Path

from flask import current_app
from fontTools.ttLib import TTFont
from fpdf import FPDF

from app.services.errors import TooLongToPrint, UnsupportedCharacters

NAVY = (27, 42, 74)
MUTED = (88, 98, 118)
GOLD = (166, 128, 33)
PLACES = {1: "1st place", 2: "2nd place", 3: "3rd place"}
TITLES = {"participation": "Certificate of Participation", "placement": "Certificate of Placement"}

W, H = 297, 210                 # A4 landscape, mm
TEXT_W = 215                    # usable text width, well inside the borders
BOTTOM = H - 34                 # nothing above the code line may pass this
# Scripts drawn in the wrong order or unjoined without text shaping: refused even when glyphs exist.
NEEDS_SHAPING = [(0x0590, 0x08FF), (0x0900, 0x0DFF), (0x0E00, 0x0EFF), (0x1000, 0x109F), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFF)]


def _fonts():
    folder = Path(current_app.static_folder) / "fonts"
    return folder / "DejaVuSans.ttf", folder / "DejaVuSans-Bold.ttf"


@cache
def _covered(path):
    return frozenset(TTFont(path).getBestCmap())


def check_text(*texts):
    """Raise UnsupportedCharacters naming every character the certificate cannot draw faithfully."""
    regular, bold = (_covered(str(p)) for p in _fonts())
    # Every character, spaces included: some (e.g. U+3000 ideographic space) are not in the font either.
    bad = sorted({ch for t in texts if t for ch in t
                  if ord(ch) not in regular or ord(ch) not in bold
                  or any(lo <= ord(ch) <= hi for lo, hi in NEEDS_SHAPING)})
    if bad:
        raise UnsupportedCharacters(bad)


def _date(dt):
    return f"{dt:%A} {dt.day} {dt:%B %Y}"


def _fit_one_line(pdf, text, style, start, smallest):
    """The largest size from start down to smallest at which text fits on one line, or None."""
    size = start
    while size >= smallest:
        pdf.set_font("DejaVu", style, size)
        if pdf.get_string_width(text) <= TEXT_W:
            return size
        size -= 1
    return None


def _size(pdf, text, style, start, smallest, line_factor=0.5, max_lines=2, floor=None):
    """The size text is drawn at: one line at the largest size from start down to smallest; failing that,
    wrapped onto at most max_lines at the largest size from smallest down to floor. Raise if neither fits."""
    size = _fit_one_line(pdf, text, style, start, smallest)
    if size is None:
        for size in range(smallest, (floor or smallest) - 1, -1):
            pdf.set_font("DejaVu", style, size)
            if len(pdf.multi_cell(TEXT_W, size * line_factor, text, dry_run=True, output="LINES")) <= max_lines:
                break
        else:
            raise TooLongToPrint()
    return size


def _block(pdf, text, style, start, smallest, line_factor=0.5, max_lines=2, floor=None):
    """Draw text centred at the size _size chooses."""
    size = _size(pdf, text, style, start, smallest, line_factor, max_lines, floor)
    pdf.set_font("DejaVu", style, size)
    pdf.set_x((W - TEXT_W) / 2)
    pdf.multi_cell(TEXT_W, size * line_factor, text, align="C")


def _page(row):
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(False)
    pdf.set_margins(0, 0, 0)
    regular, bold = _fonts()
    pdf.add_font("DejaVu", "", str(regular))
    pdf.add_font("DejaVu", "B", str(bold))
    pdf.set_title(f"{TITLES[row['kind']]}: {row['name']}")
    pdf.set_creator("EventFlow")
    pdf.add_page()
    return pdf


def _content(pdf, row, rank, top):
    """Draw everything between the borders and the code line, starting at top; return where it ends."""
    placement = row["kind"] == "placement"
    # The name is the largest text on the page: a long name that has to shrink caps the title and the place.
    name_size = _size(pdf, row["name"], "B", 34, 20, line_factor=0.48, floor=14)
    title_size, place_size = min(28, name_size), min(24, name_size)
    pdf.set_text_color(*NAVY)
    pdf.set_y(top)
    _block(pdf, TITLES[row["kind"]], "B", title_size, title_size, max_lines=1)
    rule_y = pdf.get_y() + 3
    pdf.set_draw_color(*(GOLD if placement else NAVY))
    pdf.set_line_width(0.8 if placement else 0.3)
    pdf.line(W / 2 - 30, rule_y, W / 2 + 30, rule_y)

    pdf.set_text_color(*MUTED)
    pdf.set_y(rule_y + 8)
    _block(pdf, "This certifies that", "", 13, 13, max_lines=1)
    pdf.set_text_color(*NAVY)
    pdf.set_y(pdf.get_y() + 3)
    _block(pdf, row["name"], "B", 34, 20, line_factor=0.48, floor=14)
    if row["team_name"]:
        pdf.set_text_color(*MUTED)
        pdf.set_y(pdf.get_y() + 1)
        _block(pdf, f"as a member of team {row['team_name']}", "", 13, 11, floor=10)

    pdf.set_y(pdf.get_y() + 5)
    if placement:
        pdf.set_text_color(*GOLD)
        _block(pdf, PLACES[rank], "B", place_size, place_size, max_lines=1)
        pdf.set_text_color(*MUTED)
        _block(pdf, "in", "", 13, 13, max_lines=1)
    else:
        pdf.set_text_color(*MUTED)
        _block(pdf, "took part in", "", 13, 13, max_lines=1)

    pdf.set_text_color(*NAVY)
    pdf.set_y(pdf.get_y() + 2)
    comp_size = min(20, name_size)
    _block(pdf, row["competition_title"], "B", comp_size, min(14, comp_size), floor=11)
    pdf.set_text_color(*MUTED)
    pdf.set_y(pdf.get_y() + 1)
    _block(pdf, row["event_title"], "", 14, 11, floor=9)
    pdf.set_y(pdf.get_y() + 2)
    _block(pdf, f"Held on {_date(row['starts_at'])}", "", 12, 12, max_lines=1)
    return pdf.get_y()


def build_certificate(row, rank=None):
    """One A4 landscape page for a certificate row (kind, name, competition, event, starts_at, team, code)."""
    placement = row["kind"] == "placement"
    if placement and rank not in PLACES:
        raise ValueError(f"placement certificate {row['verification_code']} has no 1st-3rd rank: {rank!r}")
    check_text(row["name"], row["team_name"], row["competition_title"], row["event_title"])

    # Measure on a throwaway page, then centre the block between the top border and the code line.
    top = 26
    end = _content(_page(row), row, rank, top)
    if end > BOTTOM:
        raise TooLongToPrint()
    top += (BOTTOM - end) / 2

    pdf = _page(row)
    # Borders: a navy frame; placement adds a gold inner rule.
    pdf.set_draw_color(*NAVY)
    pdf.set_line_width(1.2)
    pdf.rect(10, 10, W - 20, H - 20)
    pdf.set_draw_color(*(GOLD if placement else NAVY))
    pdf.set_line_width(0.6 if placement else 0.25)
    pdf.rect(14, 14, W - 28, H - 28)
    _content(pdf, row, rank, top)

    pdf.set_text_color(*NAVY)
    pdf.set_y(H - 28)
    _block(pdf, f"Verification code: {row['verification_code']}", "", 11, 11, max_lines=1)
    return bytes(pdf.output())
