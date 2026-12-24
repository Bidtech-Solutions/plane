/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import {
  ArchiveOutline,
  CloseOutline,
  DeleteOutline,
  EditOutline,
  ExportOutline,
  FileOutline,
  FileSpreadsheetOutline,
  TransferWorkItemOutline,
} from "@makeplane/propel/icons";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { TBulkExportFormat } from "@plane/types";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { setToast } from "@plane/blocks/toast";
import { cn } from "@plane/utils";
// components
import { LabelSelect } from "@/components/dropdowns/label/label-select";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { PrioritySelect } from "@/components/dropdowns/priority/priority-select";
import { StateSelect } from "@/components/dropdowns/state/state-select";
// hooks
import { useIssues } from "@/hooks/store/use-issues";
import { useMultipleSelectStore } from "@/hooks/store/use-multiple-select-store";
import { useUserPermissions } from "@/hooks/store/user";
import { useIssueStoreType } from "@/hooks/use-issue-layout-store";
import type { TSelectionHelper } from "@/hooks/use-multiple-select";
// services
import { IssueService } from "@/services/issue";
// local components
import type { TBulkOperationAction } from "./bulk-wizard-modal";
import { BulkOperationsWizardModal } from "./bulk-wizard-modal";

type Props = {
  className?: string;
  selectionHelpers: TSelectionHelper;
};

const issueService = new IssueService();

export const IssueBulkOperationsRoot = observer(function IssueBulkOperationsRoot(props: Props) {
  const { className, selectionHelpers } = props;
  const { workspaceSlug, projectId } = useParams();
  const { t } = useTranslation();

  // store hooks
  const { isSelectionActive, selectedEntityIds } = useMultipleSelectStore();
  const storeType = useIssueStoreType();
  const { issues: issuesStore } = useIssues(storeType);
  const { allowPermissions } = useUserPermissions();

  // local states
  const [isQuickUpdating, setIsQuickUpdating] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [pendingAssigneeIds, setPendingAssigneeIds] = useState<string[]>([]);
  const [pendingLabelIds, setPendingLabelIds] = useState<string[]>([]);
  const [wizardState, setWizardState] = useState<{
    isOpen: boolean;
    action: TBulkOperationAction;
    step: 1 | 2;
  }>({
    isOpen: false,
    action: "edit",
    step: 1,
  });

  const slug = workspaceSlug?.toString() ?? "";
  const pid = projectId?.toString() ?? "";

  const isProjectAdmin =
    !!slug && !!pid && allowPermissions([EUserPermissions.ADMIN], EUserPermissionsLevel.PROJECT, slug, pid);

  if (!isSelectionActive || selectionHelpers.isSelectionDisabled || !slug || !pid) return null;

  const runQuickUpdate = async (
    properties: Parameters<typeof issueService.bulkOperations>[2]["properties"],
    modes?: Parameters<typeof issueService.bulkOperations>[2]["modes"]
  ) => {
    setIsQuickUpdating(true);
    try {
      const payload = {
        issue_ids: selectedEntityIds,
        properties,
        modes,
      };
      if ("bulkUpdateProperties" in issuesStore && typeof issuesStore.bulkUpdateProperties === "function") {
        await issuesStore.bulkUpdateProperties(slug, pid, payload);
      } else {
        await issueService.bulkOperations(slug, pid, payload);
      }
      setToast({
        type: "success",
        title: t("bulk_ops.toasts.success_title"),
        message: t("bulk_ops.toasts.edit_success", { count: selectedEntityIds.length }),
      });
      selectionHelpers.handleClearSelection();
    } catch {
      setToast({
        type: "error",
        title: t("error"),
        message: t("bulk_ops.toasts.error_message"),
      });
    } finally {
      setIsQuickUpdating(false);
    }
  };

  const runExport = async (format: TBulkExportFormat) => {
    setIsExporting(true);
    try {
      const filename = await issueService.bulkExportIssues(slug, pid, { issue_ids: selectedEntityIds, format });
      setToast({
        type: "success",
        title: t("bulk_ops.toasts.export_title"),
        message: t("bulk_ops.toasts.export_success", { count: selectedEntityIds.length, filename }),
      });
    } catch {
      setToast({ type: "error", title: t("error"), message: t("bulk_ops.toasts.export_error") });
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <>
      <BulkOperationsWizardModal
        isOpen={wizardState.isOpen}
        onClose={() => setWizardState((prev) => ({ ...prev, isOpen: false }))}
        workspaceSlug={slug}
        projectId={pid}
        selectedIssueIds={selectedEntityIds}
        initialAction={wizardState.action}
        initialStep={wizardState.step}
        onSuccess={() => selectionHelpers.handleClearSelection()}
      />

      <div className={cn("pointer-events-none sticky bottom-3 left-0 z-[15] flex justify-center px-3.5", className)}>
        <div className="pointer-events-auto flex max-w-full flex-wrap items-center gap-2 rounded-xl border border-strong bg-surface-1 px-3 py-2 shadow-raised-200">
          {/* Selected counter + clear */}
          <div className="flex items-center gap-1.5 border-r border-subtle pr-2">
            <span className="rounded-md bg-accent-primary px-2 py-0.5 text-caption-sm-semibold text-on-color">
              {selectedEntityIds.length}
            </span>
            <span className="text-caption-sm-medium whitespace-nowrap text-primary">{t("bulk_ops.bar.selected")}</span>
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={t("bulk_ops.bar.clear")}
              icon={<Icon icon={<CloseOutline className="size-3.5" />} />}
              onClick={selectionHelpers.handleClearSelection}
              disabled={isQuickUpdating}
            />
          </div>

          {/* Quick State */}
          <StateSelect
            projectId={pid}
            value={null}
            onChange={(stateId) => void runQuickUpdate({ state_id: stateId })}
            variant="pill-lg"
            placeholder={t("common.state")}
            disabled={isQuickUpdating}
          />

          {/* Quick Priority */}
          <PrioritySelect
            value={null}
            onChange={(priority) => void runQuickUpdate({ priority })}
            variant="pill-lg"
            placeholder={t("common.priority")}
            disabled={isQuickUpdating}
          />

          {/* Quick Add Assignees: picked in the open menu, added when it closes */}
          <MemberSelect
            multiple
            projectId={pid}
            value={pendingAssigneeIds}
            onChange={setPendingAssigneeIds}
            onClose={() => {
              if (pendingAssigneeIds.length > 0)
                void runQuickUpdate({ assignee_ids: pendingAssigneeIds }, { assignee_ids: "add" });
              setPendingAssigneeIds([]);
            }}
            variant="pill-lg"
            placeholder={t("common.assignees")}
            disabled={isQuickUpdating}
          />

          {/* Quick Add Labels: picked in the open menu, added when it closes */}
          <LabelSelect
            projectId={pid}
            value={pendingLabelIds}
            onChange={setPendingLabelIds}
            onClose={() => {
              if (pendingLabelIds.length > 0) void runQuickUpdate({ label_ids: pendingLabelIds }, { label_ids: "add" });
              setPendingLabelIds([]);
            }}
            variant="pill-lg"
            placeholder={t("common.labels")}
            disabled={isQuickUpdating}
          />

          {/* Action Buttons */}
          <div className="flex items-center gap-1.5 border-l border-subtle pl-2">
            <Button
              variant="primary"
              size="sm"
              stretch="auto"
              type="button"
              disabled={isQuickUpdating}
              label={t("bulk_ops.bar.wizard")}
              icon={<Icon icon={<EditOutline className="size-3.5" />} />}
              iconPosition="start"
              onClick={() => setWizardState({ isOpen: true, action: "edit", step: 1 })}
            />
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              type="button"
              disabled={isQuickUpdating}
              label={t("bulk_ops.bar.move")}
              icon={<Icon icon={<TransferWorkItemOutline className="size-3.5" />} />}
              iconPosition="start"
              onClick={() => setWizardState({ isOpen: true, action: "move", step: 2 })}
            />
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              type="button"
              disabled={isQuickUpdating}
              label={t("bulk_ops.bar.archive")}
              icon={<Icon icon={<ArchiveOutline className="size-3.5" />} />}
              iconPosition="start"
              onClick={() => setWizardState({ isOpen: true, action: "archive", step: 2 })}
            />
            <Menu>
              <MenuTrigger
                render={
                  <Button
                    variant="secondary"
                    size="sm"
                    stretch="auto"
                    type="button"
                    disabled={isQuickUpdating || isExporting}
                    label={t("bulk_ops.bar.export")}
                    icon={<Icon icon={<ExportOutline className="size-3.5" />} />}
                    iconPosition="start"
                  />
                }
              />
              <MenuContent side="top" align="end">
                <MenuItem
                  icon={<Icon icon={FileSpreadsheetOutline} />}
                  label={t("bulk_ops.export.xlsx")}
                  onClick={() => void runExport("xlsx")}
                />
                <MenuItem
                  icon={<Icon icon={FileOutline} />}
                  label={t("bulk_ops.export.csv")}
                  onClick={() => void runExport("csv")}
                />
              </MenuContent>
            </Menu>
            {isProjectAdmin && (
              <Button
                variant="danger-outline"
                size="sm"
                stretch="auto"
                type="button"
                disabled={isQuickUpdating}
                label={t("bulk_ops.bar.delete")}
                icon={<Icon icon={<DeleteOutline className="size-3.5" />} />}
                iconPosition="start"
                onClick={() => setWizardState({ isOpen: true, action: "delete", step: 2 })}
              />
            )}
          </div>
        </div>
      </div>
    </>
  );
});
