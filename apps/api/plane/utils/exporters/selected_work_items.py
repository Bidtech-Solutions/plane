# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Excel and CSV files for the work items picked in the list's bulk-selection bar."""

import csv
import struct
from functools import lru_cache
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.drawing.image import Image as OpenpyxlImage
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from plane.utils.exporters.recap_excel import (
    BOLD_FONT,
    BODY_FONT,
    CELL_BORDER,
    COLUMN_MAX_WIDTHS,
    DETAIL_HEADERS,
    HEADER_FILL,
    _safe,
    _style_table_header,
    _write_detail_row,
    detail_row_values,
)

LOGO_PATH = Path(__file__).parent / "assets" / "bidtech-logo.png"
LOGO_HEIGHT_PX = 44
TITLE_ROW = 4
TABLE_HEADER_ROW = 10


class _PngImage(OpenpyxlImage):
    """An openpyxl image built from PNG bytes, so inserting the logo does not need Pillow."""

    def __init__(self, data: bytes, width: int, height: int):
        self.ref = data
        self._bytes = data
        self.format = "png"
        self.width = width
        self.height = height

    def _data(self) -> bytes:
        return self._bytes


@lru_cache(maxsize=1)
def _logo_png() -> tuple[bytes, int, int] | None:
    try:
        data = LOGO_PATH.read_bytes()
    except OSError:
        return None
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return data, width, height


def _add_logo(ws) -> None:
    logo = _logo_png()
    if not logo:
        return
    data, width, height = logo
    image = _PngImage(data, round(width * LOGO_HEIGHT_PX / height), LOGO_HEIGHT_PX)
    ws.add_image(image, "A1")


def generate_selected_workbook(meta: dict[str, Any], rows: list[dict[str, Any]]) -> bytes:
    """One-sheet workbook: Bidtech logo top left, export details, then the work item table."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Work Items"
    col_count = len(DETAIL_HEADERS)
    last_col = get_column_letter(col_count)

    # Rows 1-2 hold the logo.
    for row_idx in (1, 2):
        ws.row_dimensions[row_idx].height = 18
    _add_logo(ws)

    ws.merge_cells(f"A{TITLE_ROW}:{last_col}{TITLE_ROW}")
    title = ws.cell(row=TITLE_ROW, column=1, value=_safe(f"Ekspor Work Item — {meta.get('project_name', '')}"))
    title.font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    title.fill = HEADER_FILL
    title.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[TITLE_ROW].height = 28

    info = [
        ("Workspace", meta.get("workspace_name", "")),
        ("Project", meta.get("project_name", "")),
        ("Jumlah Work Item", len(rows)),
        ("Diekspor Oleh", meta.get("exported_by", "")),
        ("Dibuat Pada", meta.get("generated_at", "")),
    ]
    for offset, (label, value) in enumerate(info):
        row_idx = TITLE_ROW + 1 + offset
        # Labels span A:B and values C:F, since column A is narrow (it holds "No").
        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=2)
        ws.merge_cells(start_row=row_idx, start_column=3, end_row=row_idx, end_column=6)
        label_cell = ws.cell(row=row_idx, column=1, value=label)
        label_cell.font = BOLD_FONT
        value_cell = ws.cell(row=row_idx, column=3, value=_safe(value))
        value_cell.font = BODY_FONT
        value_cell.alignment = Alignment(horizontal="left")
        for col_idx in range(1, 7):
            ws.cell(row=row_idx, column=col_idx).border = CELL_BORDER

    for col_idx, header in enumerate(DETAIL_HEADERS, start=1):
        ws.cell(row=TABLE_HEADER_ROW, column=col_idx, value=header)
    _style_table_header(ws, TABLE_HEADER_ROW, col_count)
    ws.freeze_panes = f"A{TABLE_HEADER_ROW + 1}"
    ws.auto_filter.ref = f"A{TABLE_HEADER_ROW}:{last_col}{TABLE_HEADER_ROW + max(len(rows), 1)}"

    for idx, item in enumerate(rows, start=1):
        _write_detail_row(ws, TABLE_HEADER_ROW + idx, idx, item, zebra=(idx % 2 == 0))

    # Size columns by the table alone: the title and info cells above it are merged across columns.
    for col_idx in range(1, col_count + 1):
        cells = [
            ws.cell(row=r, column=col_idx).value for r in range(TABLE_HEADER_ROW, TABLE_HEADER_ROW + len(rows) + 1)
        ]
        longest = max((len(line) for v in cells if v is not None for line in str(v).splitlines()), default=0)
        cap = COLUMN_MAX_WIDTHS.get(col_idx, 36)
        ws.column_dimensions[get_column_letter(col_idx)].width = max(10 if col_idx > 1 else 6, min(longest + 3, cap))

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def generate_selected_csv(rows: list[dict[str, Any]]) -> bytes:
    """CSV with the same columns as the workbook table. UTF-8 with a BOM so Excel reads accents."""
    out = StringIO()
    writer = csv.writer(out)
    writer.writerow(DETAIL_HEADERS)
    for idx, item in enumerate(rows, start=1):
        writer.writerow(detail_row_values(idx, item))
    return ("\ufeff" + out.getvalue()).encode("utf-8")
