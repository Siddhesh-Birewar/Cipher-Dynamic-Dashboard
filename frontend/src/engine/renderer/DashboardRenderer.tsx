import type { GrievanceDetail } from '@/shared/api';
import { ContentGrid } from '@/shared/components/layout';
import type { CaseDashboardDefinition, ResolutionPredictionContract } from '../types';
import { WidgetRenderer } from '../widgets';
import { FeatureAvailabilityRenderer } from './FeatureAvailabilityRenderer';
import { SectionRenderer } from './SectionRenderer';

export interface DashboardRendererProps {
  definition: CaseDashboardDefinition;
  grievance: GrievanceDetail;
  prediction?: ResolutionPredictionContract | null;
  actorContext: Record<string, unknown>;
  isSavingFields?: boolean;
  saveError?: string | null;
  saveSuccess?: string | null;
  onSaveFields?: (values: Record<string, unknown>) => void;
}

export function DashboardRenderer({
  definition,
  grievance,
  prediction,
  actorContext,
  isSavingFields = false,
  saveError = null,
  saveSuccess = null,
  onSaveFields,
}: DashboardRendererProps) {
  const fieldValues = (grievance.dynamic_fields ?? {}) as Record<string, unknown>;
  const caseContext: Record<string, unknown> = {
    grievance_id: grievance.grievance_id,
    status: grievance.status,
    priority: grievance.priority,
    is_emergency: grievance.is_emergency,
  };

  const widgets = definition.widgets;
  const headerWidget = widgets.find((w) => w.widget_type === 'CASE_HEADER');
  const restrictedWidget = widgets.find((w) => w.widget_type === 'RESTRICTED_NOTICE');
  const detailWidgets = widgets.filter(
    (w) =>
      w.widget_type !== 'CASE_HEADER' &&
      w.widget_type !== 'RESTRICTED_NOTICE' &&
      w.widget_type !== 'PRIORITY_STATUS_STRIP' &&
      w.widget_type !== 'ASSIGNMENT_PANEL',
  );

  return (
    <div className="space-y-4">
      {restrictedWidget ? (
        <WidgetRenderer
          widget={restrictedWidget}
          grievance={grievance}
          workflow={definition.workflow}
          prediction={prediction}
        />
      ) : null}

      {headerWidget ? (
        <WidgetRenderer
          widget={headerWidget}
          grievance={grievance}
          workflow={definition.workflow}
          prediction={prediction}
        />
      ) : null}

      <FeatureAvailabilityRenderer
        features={definition.feature_availability}
        sensitivityRestrictions={definition.sensitivity_restrictions}
        isFallback={definition.is_fallback}
        fallbackReason={definition.fallback_reason}
      />

      {definition.sections.map((section) => (
        <SectionRenderer
          key={section.section_id}
          section={section}
          fieldValues={fieldValues}
          caseContext={caseContext}
          actorContext={actorContext}
          isSavingFields={isSavingFields}
          saveError={saveError}
          saveSuccess={saveSuccess}
          onSaveFields={onSaveFields}
        />
      ))}

      <ContentGrid columns={2}>
        {detailWidgets.map((widget) => (
          <WidgetRenderer
            key={widget.widget_id}
            widget={widget}
            grievance={grievance}
            workflow={definition.workflow}
            prediction={prediction}
          />
        ))}
      </ContentGrid>
    </div>
  );
}
