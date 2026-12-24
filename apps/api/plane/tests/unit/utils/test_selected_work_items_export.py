# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import csv
from io import BytesIO, StringIO
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from plane.utils.exporters.recap_excel import DETAIL_HEADERS
from plane.utils.exporters.selected_work_items import (
    LOGO_PATH,
    TABLE_HEADER_ROW,
    generate_selected_csv,
    generate_selected_workbook,
)

ROWS = [
    {
        "identifier": "BQ-1",
        "name": "Siapkan laporan bulanan",
        "project_name": "Bidtech QA",
        "state_name": "Backlog",
        "state_group": "backlog",
        "priority": "urgent",
        "assignees": "Admin Bidtech",
        "labels": "finance",
    },
    {
        "identifier": "BQ-2",
        "name": '=HYPERLINK("https://evil.test","click")',
        "project_name": "Bidtech QA",
        "state_name": "Done",
        "state_group": "completed",
        "priority": "none",
    },
]
META = {
    "workspace_name": "Bidtech",
    "project_name": "Bidtech QA",
    "exported_by": "Admin Bidtech",
    "generated_at": "2026-12-24 10:00",
}


@pytest.mark.unit
class TestSelectedWorkbook:
    def test_embeds_the_bidtech_logo_at_a1(self):
        content = generate_selected_workbook(META, ROWS)

        with ZipFile(BytesIO(content)) as archive:
            media = [name for name in archive.namelist() if name.startswith("xl/media/")]
            assert len(media) == 1
            assert archive.read(media[0]) == LOGO_PATH.read_bytes()
            drawing = archive.read("xl/drawings/drawing1.xml").decode()
        # Anchored at column 0, row 0: cell A1.
        assert "<from><col>0</col><colOff>0</colOff><row>0</row>" in drawing

    def test_writes_details_and_the_table(self):
        ws = load_workbook(BytesIO(generate_selected_workbook(META, ROWS))).active

        assert ws.title == "Work Items"
        assert "Bidtech QA" in ws["A4"].value
        assert [ws.cell(row=TABLE_HEADER_ROW, column=c).value for c in range(1, len(DETAIL_HEADERS) + 1)] == (
            DETAIL_HEADERS
        )
        first = TABLE_HEADER_ROW + 1
        assert ws.cell(row=first, column=2).value == "BQ-1"
        assert ws.cell(row=first, column=7).value == "Urgent"
        assert ws.freeze_panes == f"A{first}"

    def test_neutralises_formula_injection(self):
        ws = load_workbook(BytesIO(generate_selected_workbook(META, ROWS))).active

        assert ws.cell(row=TABLE_HEADER_ROW + 2, column=3).value.startswith("'=")


@pytest.mark.unit
class TestSelectedCsv:
    def test_has_a_bom_headers_and_one_line_per_work_item(self):
        content = generate_selected_csv(ROWS)

        assert content.startswith("\ufeff".encode())
        rows = list(csv.reader(StringIO(content.decode("utf-8-sig"))))
        assert rows[0] == DETAIL_HEADERS
        assert len(rows) == len(ROWS) + 1
        assert rows[1][1] == "BQ-1" and rows[1][6] == "Urgent"

    def test_neutralises_formula_injection(self):
        rows = list(csv.reader(StringIO(generate_selected_csv(ROWS).decode("utf-8-sig"))))

        assert rows[2][2].startswith("'=")
