import type { AuthorizedWorkflowRepresentation } from '../types';
import { ProgressIndicator, WorkflowStep } from '@/shared/components/grievance';
import { UnavailableState } from '@/shared/components/feedback';

export interface WorkflowRendererProps {
  workflow: AuthorizedWorkflowRepresentation;
}

export function WorkflowRenderer({ workflow }: WorkflowRendererProps) {
  const stages = workflow.stages;
  if (stages.length === 0) {
    return (
      <UnavailableState
        title="Workflow Stages Unavailable"
        badgeText="No Stages"
        reason="No domain workflow stages are defined for this configuration."
      />
    );
  }

  const completedCount = stages.filter((s) => s.completion_state === 'COMPLETED').length;

  return (
    <div className="space-y-3">
      {workflow.is_demo_workflow ? (
        <div
          role="note"
          className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] px-2.5 py-1.5 text-[11px] text-[var(--cipher-text-primary)]"
        >
          Demonstration workflow stages (human authorization required for transitions).
        </div>
      ) : null}

      <ProgressIndicator
        label={workflow.display_name}
        completed={completedCount}
        total={stages.length}
      />

      <ol className="space-y-2">
        {stages
          .filter((stage) => stage.applicable)
          .map((stage) => {
            const uiStatus =
              stage.completion_state === 'COMPLETED'
                ? 'completed'
                : stage.completion_state === 'ACTIVE'
                  ? 'active'
                  : 'pending';
            const tasks = stage.required_tasks;
            return (
              <WorkflowStep
                key={stage.stage_id}
                stepNumber={stage.sequence}
                title={stage.label}
                status={uiStatus}
                description={tasks.length > 0 ? `Tasks: ${tasks.join(' · ')}` : undefined}
                checkpointNote={
                  !stage.permitted_for_current_user
                    ? 'Restricted to officers with update permissions.'
                    : undefined
                }
              />
            );
          })}
      </ol>
    </div>
  );
}
