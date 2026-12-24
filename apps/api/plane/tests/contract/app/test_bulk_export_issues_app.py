# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Exporting selected work items returns an .xlsx or .csv of just those items in the URL project."""

import csv
from io import BytesIO, StringIO
from uuid import uuid4

import pytest
from openpyxl import load_workbook
from rest_framework import status

from plane.db.models import Issue, Project, ProjectMember, WorkspaceMember
from plane.utils.exporters.selected_work_items import TABLE_HEADER_ROW


def _project(workspace, user, identifier, role=20):
    project = Project.objects.create(name=identifier, identifier=identifier, workspace=workspace, created_by=user)
    ProjectMember.objects.create(project=project, member=user, workspace=workspace, role=role, is_active=True)
    return project


def _issue(workspace, project, user, name):
    issue = Issue(name=name, workspace=workspace, project=project)
    issue.save(created_by_id=user.id)
    return issue


def _export(client, workspace, project, issue_ids, export_format="xlsx"):
    return client.post(
        f"/api/workspaces/{workspace.slug}/projects/{project.id}/bulk-export-issues/",
        {"issue_ids": [str(i) for i in issue_ids], "format": export_format},
        format="json",
    )


@pytest.mark.contract
@pytest.mark.django_db
class TestBulkExportIssues:
    def test_xlsx_lists_the_selected_work_items(self, session_client, workspace, create_user):
        project = _project(workspace, create_user, "EXP")
        first = _issue(workspace, project, create_user, "First")
        _issue(workspace, project, create_user, "Not selected")
        second = _issue(workspace, project, create_user, "Second")

        response = _export(session_client, workspace, project, [second.id, first.id])

        assert response.status_code == status.HTTP_200_OK
        assert response["Content-Type"].startswith("application/vnd.openxmlformats")
        assert ".xlsx" in response["Content-Disposition"]
        ws = load_workbook(BytesIO(response.content)).active
        names = [ws.cell(row=r, column=3).value for r in range(TABLE_HEADER_ROW + 1, ws.max_row + 1)]
        assert names == ["First", "Second"]

    def test_csv_format(self, session_client, workspace, create_user):
        project = _project(workspace, create_user, "CSV")
        issue = _issue(workspace, project, create_user, "Only one")

        response = _export(session_client, workspace, project, [issue.id], "csv")

        assert response.status_code == status.HTTP_200_OK
        assert response["Content-Type"].startswith("text/csv")
        rows = list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))
        assert [row[2] for row in rows[1:]] == ["Only one"]

    def test_work_items_of_another_project_are_left_out(self, session_client, workspace, create_user):
        project = _project(workspace, create_user, "ONE")
        other = _project(workspace, create_user, "TWO")
        mine = _issue(workspace, project, create_user, "Mine")
        foreign = _issue(workspace, other, create_user, "Foreign")

        response = _export(session_client, workspace, project, [mine.id, foreign.id], "csv")

        rows = list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))
        assert [row[2] for row in rows[1:]] == ["Mine"]

    def test_only_foreign_work_items_is_404(self, session_client, workspace, create_user):
        project = _project(workspace, create_user, "EMP")
        other = _project(workspace, create_user, "OTH")
        foreign = _issue(workspace, other, create_user, "Foreign")

        response = _export(session_client, workspace, project, [foreign.id])

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.parametrize(
        "payload",
        [
            {"issue_ids": [], "format": "xlsx"},
            {"issue_ids": ["not-a-uuid"], "format": "xlsx"},
            {"issue_ids": [str(uuid4())], "format": "pdf"},
        ],
    )
    def test_bad_input_is_400(self, session_client, workspace, create_user, payload):
        project = _project(workspace, create_user, "BAD")

        response = session_client.post(
            f"/api/workspaces/{workspace.slug}/projects/{project.id}/bulk-export-issues/", payload, format="json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_guest_cannot_export(self, session_client, workspace, create_user):
        # A workspace admin passes on any project they belong to, so make the caller a plain member.
        WorkspaceMember.objects.filter(workspace=workspace, member=create_user).update(role=15)
        project = _project(workspace, create_user, "GST", role=5)
        issue = _issue(workspace, project, create_user, "Hidden")

        response = _export(session_client, workspace, project, [issue.id])

        assert response.status_code == status.HTTP_403_FORBIDDEN
