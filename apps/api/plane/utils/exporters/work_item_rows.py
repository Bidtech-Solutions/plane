# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Flat, export-ready rows for work items, shared by the work recap and the selected-items export."""

from typing import Any

from django.utils import timezone

from plane.db.models import Issue, User

# The related objects build_work_item_row reads; apply them to the queryset to avoid N+1 queries.
WORK_ITEM_ROW_SELECT_RELATED = ("project", "state", "estimate_point")
WORK_ITEM_ROW_PREFETCH_RELATED = ("assignees", "labels", "issue_module__module")


def format_user_name(user: User) -> str:
    full_name = f"{user.first_name or ''} {user.last_name or ''}".strip()
    return full_name or user.display_name or user.email


def build_work_item_row(issue: Issue, last_cycles: dict) -> dict[str, Any]:
    """Return one work item as plain values; `last_cycles` maps issue id to its latest CycleIssue."""
    project = issue.project
    cycle_issue = last_cycles.get(issue.id)
    return {
        "id": str(issue.id),
        "identifier": f"{project.identifier}-{issue.sequence_id}" if project else str(issue.sequence_id),
        "name": issue.name,
        "project_id": str(issue.project_id),
        "project_name": project.name if project else "",
        "state_name": issue.state.name if issue.state else "",
        "state_group": issue.state.group if issue.state else "",
        "priority": issue.priority or "none",
        "assignees": ", ".join(format_user_name(a) for a in issue.assignees.all()),
        "labels": ", ".join(label.name for label in issue.labels.all()),
        "cycle_name": cycle_issue.cycle.name if cycle_issue and cycle_issue.cycle else "",
        "modules": ", ".join(im.module.name for im in issue.issue_module.all() if getattr(im, "module", None)),
        "start_date": issue.start_date.isoformat() if issue.start_date else "",
        "target_date": issue.target_date.isoformat() if issue.target_date else "",
        "completed_at": (
            timezone.localtime(issue.completed_at).strftime("%Y-%m-%d %H:%M") if issue.completed_at else ""
        ),
        "estimate": str(issue.estimate_point.value) if issue.estimate_point else "",
        "description": (issue.description_stripped or "").strip(),
    }
