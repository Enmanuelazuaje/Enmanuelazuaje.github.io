"""
style.py — one visual language for the whole workbook.

Every fill, font and number format lives here so that fifteen sheets look like
they were built by one person on one afternoon. The colour code is the standard
financial-modelling convention, and 00_README states it so a reviewer can read
a cell's provenance from its font colour alone:

    blue   = hardcoded input, safe to edit
    black  = formula computed on this sheet
    green  = link to another sheet
"""

from __future__ import annotations

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "Arial"

# --- palette --------------------------------------------------------------
NAVY = "1F3864"
NAVY_MID = "2E5496"
STEEL = "8EA9DB"
BAND = "D9E1F2"
BAND_SOFT = "EDF2FA"
PAPER = "F7F9FC"
GREY_RULE = "BFBFBF"
GREY_TEXT = "595959"
GREEN_FILL = "C6EFCE"
GREEN_TEXT = "006100"
RED_FILL = "FFC7CE"
RED_TEXT = "9C0006"
AMBER_FILL = "FFEB9C"
AMBER_TEXT = "9C6500"
INPUT_FILL = "FFF2CC"

INK_INPUT = "0000FF"    # hardcoded input
INK_FORMULA = "000000"  # computed here
INK_LINK = "008000"     # pulled from another sheet

# --- number formats -------------------------------------------------------
MONEY2 = '"$"#,##0.00;("$"#,##0.00);"-"'
MONEY0 = '"$"#,##0;("$"#,##0);"-"'
INT = '#,##0;(#,##0);"-"'
DEC1 = '#,##0.0;(#,##0.0);"-"'
PCT1 = '0.0%;(0.0%);"-"'
PCT0 = '0%;(0%);"-"'
DATE_FMT = 'dd-mmm-yyyy;dd-mmm-yyyy;"n/a"'
MONTH_FMT = 'mmm-yy;mmm-yy;"n/a"'
TEXT_FMT = "@"

THIN = Side(style="thin", color=GREY_RULE)
HAIR = Side(style="hair", color=GREY_RULE)
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
UNDERLINE = Border(bottom=Side(style="thin", color=NAVY))
TOP_RULE = Border(top=Side(style="medium", color=NAVY))


def title(ws, cell, text, size=16):
    ws[cell] = text
    ws[cell].font = Font(name=FONT, size=size, bold=True, color=NAVY)


def subtitle(ws, cell, text):
    ws[cell] = text
    ws[cell].font = Font(name=FONT, size=10, italic=True, color=GREY_TEXT)


def section(ws, cell, text):
    """A section rule: navy caps with a hairline under the whole band."""
    ws[cell] = text.upper()
    ws[cell].font = Font(name=FONT, size=11, bold=True, color=NAVY)
    ws[cell].border = UNDERLINE


def note(ws, cell, text, italic=True):
    ws[cell] = text
    ws[cell].font = Font(name=FONT, size=9, italic=italic, color=GREY_TEXT)
    ws[cell].alignment = Alignment(vertical="top", wrap_text=True)


def header_row(ws, row, headers, start_col=1, height=30, wrap=True):
    """Write a banded header row and return the last column index used."""
    for offset, text in enumerate(headers):
        cell = ws.cell(row=row, column=start_col + offset, value=text)
        cell.font = Font(name=FONT, size=9, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=wrap)
        cell.border = BOX
    ws.row_dimensions[row].height = height
    return start_col + len(headers) - 1


def sub_header_row(ws, row, headers, start_col=1):
    for offset, text in enumerate(headers):
        cell = ws.cell(row=row, column=start_col + offset, value=text)
        cell.font = Font(name=FONT, size=9, bold=True, color=NAVY)
        cell.fill = PatternFill("solid", fgColor=BAND)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BOX
    return start_col + len(headers) - 1


def body(cell, fmt=None, ink=INK_FORMULA, bold=False, align=None,
         size=9, fill=None, border=True, wrap=False):
    cell.font = Font(name=FONT, size=size, bold=bold, color=ink)
    if fmt:
        cell.number_format = fmt
    if align or wrap:
        cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=wrap)
    if fill:
        cell.fill = PatternFill("solid", fgColor=fill)
    if border:
        cell.border = BOX
    return cell


def input_cell(ws, ref, value, fmt=None):
    cell = ws[ref]
    cell.value = value
    cell.font = Font(name=FONT, size=10, bold=True, color=INK_INPUT)
    cell.fill = PatternFill("solid", fgColor=INPUT_FILL)
    cell.border = BOX
    cell.alignment = Alignment(horizontal="center", vertical="center")
    if fmt:
        cell.number_format = fmt
    return cell


def label(ws, ref, text, bold=False, size=10, ink=INK_FORMULA, wrap=False):
    cell = ws[ref]
    cell.value = text
    cell.font = Font(name=FONT, size=size, bold=bold, color=ink)
    cell.alignment = Alignment(vertical="center", wrap_text=wrap)
    return cell


def widths(ws, spec: dict):
    for col, width in spec.items():
        key = col if isinstance(col, str) else get_column_letter(col)
        ws.column_dimensions[key].width = width


def sheet_chrome(ws, tab_color=NAVY_MID, gridlines=True, zoom=90):
    ws.sheet_properties.tabColor = tab_color
    ws.sheet_view.showGridLines = gridlines
    ws.sheet_view.zoomScale = zoom


def kpi_card(ws, anchor_row, anchor_col, caption, formula, fmt, sub=None):
    """A 3-row x 2-col KPI tile. Returns the row after the card."""
    c1 = get_column_letter(anchor_col)
    c2 = get_column_letter(anchor_col + 1)

    ws.merge_cells(f"{c1}{anchor_row}:{c2}{anchor_row}")
    head = ws[f"{c1}{anchor_row}"]
    head.value = caption.upper()
    head.font = Font(name=FONT, size=8, bold=True, color="FFFFFF")
    head.fill = PatternFill("solid", fgColor=NAVY)
    head.alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells(f"{c1}{anchor_row + 1}:{c2}{anchor_row + 1}")
    val = ws[f"{c1}{anchor_row + 1}"]
    val.value = formula
    val.font = Font(name=FONT, size=18, bold=True, color=NAVY)
    val.fill = PatternFill("solid", fgColor=PAPER)
    val.alignment = Alignment(horizontal="center", vertical="center")
    val.number_format = fmt
    ws.row_dimensions[anchor_row + 1].height = 34

    ws.merge_cells(f"{c1}{anchor_row + 2}:{c2}{anchor_row + 2}")
    foot = ws[f"{c1}{anchor_row + 2}"]
    foot.value = sub or ""
    foot.font = Font(name=FONT, size=8, italic=True, color=GREY_TEXT)
    foot.fill = PatternFill("solid", fgColor=PAPER)
    foot.alignment = Alignment(horizontal="center", vertical="center")

    for r in range(anchor_row, anchor_row + 3):
        for c in (anchor_col, anchor_col + 1):
            ws.cell(row=r, column=c).border = BOX
    return anchor_row + 4
