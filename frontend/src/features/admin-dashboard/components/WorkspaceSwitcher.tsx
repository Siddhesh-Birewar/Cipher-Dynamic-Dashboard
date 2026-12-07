import { Layers, ShieldAlert } from 'lucide-react';
import type { WorkspaceDashboardDefinitionResponse } from '@/shared/api';
import {
  Label,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/shared/components/ui';
import { formatWorkspaceLabel } from '../utils/adminQueueHelpers';

export interface WorkspaceSwitcherProps {
  workspaceIds: readonly string[];
  activeWorkspaceId: string;
  onWorkspaceChange: (workspaceId: string) => void;
}

export function WorkspaceSwitcher({
  workspaceIds,
  activeWorkspaceId,
  onWorkspaceChange,
}: WorkspaceSwitcherProps) {
  if (workspaceIds.length <= 1) {
    return null;
  }

  return (
    <div className="flex items-center gap-2">
      <Label
        htmlFor="admin-workspace-select"
        className="inline-flex items-center gap-1.5 whitespace-nowrap"
      >
        <Layers className="h-3.5 w-3.5 text-[var(--cipher-accent)]" aria-hidden="true" />
        <span>Workspace</span>
      </Label>
      <Select value={activeWorkspaceId} onValueChange={onWorkspaceChange}>
        <SelectTrigger
          id="admin-workspace-select"
          aria-label="Active workspace"
          className="min-w-[200px] bg-[var(--cipher-surface)]"
        >
          <SelectValue placeholder="Select workspace" />
        </SelectTrigger>
        <SelectContent>
          {workspaceIds.map((wsId) => (
            <SelectItem key={wsId} value={wsId}>
              {formatWorkspaceLabel(wsId)}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

export interface WorkspaceMetadataBarProps {
  workspaceDef: WorkspaceDashboardDefinitionResponse | undefined;
  restrictedAggregateNote: string | null | undefined;
}

export function WorkspaceMetadataBar({
  workspaceDef,
  restrictedAggregateNote,
}: WorkspaceMetadataBarProps) {
  const restrictions = workspaceDef?.sensitivity_restrictions ?? [];
  const hasMetadata = Boolean(workspaceDef) || Boolean(restrictedAggregateNote);

  if (!hasMetadata) {
    return null;
  }

  return (
    <div className="space-y-2">
      {workspaceDef ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface)]/75 px-3 py-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium text-[var(--cipher-text-primary)]">
              {workspaceDef.display_name}
            </span>
            <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--cipher-text-secondary)]">
              {workspaceDef.workspace_id}
            </span>
            <span
              className={
                workspaceDef.is_restricted
                  ? 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-critical)]'
                  : 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-success)]/40 bg-[var(--cipher-success-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-success)]'
              }
            >
              {workspaceDef.is_restricted ? 'Restricted Cell' : 'Standard Clearance'}
            </span>
          </div>
          {restrictions.length > 0 ? (
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="text-[var(--cipher-text-secondary)]">Safeguards:</span>
              {restrictions.map((tag) => (
                <span
                  key={tag}
                  className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--cipher-text-secondary)]"
                >
                  {tag}
                </span>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}

      {restrictedAggregateNote ? (
        <div
          role="note"
          className="flex items-start gap-2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-3 py-2 text-xs text-[var(--cipher-text-secondary)]"
        >
          <ShieldAlert
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--cipher-warning)]"
            aria-hidden="true"
          />
          <span>{restrictedAggregateNote}</span>
        </div>
      ) : null}
    </div>
  );
}
