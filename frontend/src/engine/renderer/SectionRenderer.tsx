import { useMemo } from 'react';
import { FieldRenderer } from '../fields';
import { DynamicFormRenderer } from '../forms';
import type { AuthorizedDashboardSection } from '../types';
import { InformationCard } from '@/shared/components/data-display';
import { ContentGrid } from '@/shared/components/layout';

export interface SectionRendererProps {
  section: AuthorizedDashboardSection;
  fieldValues: Record<string, unknown>;
  caseContext: Record<string, unknown>;
  actorContext: Record<string, unknown>;
  isSavingFields?: boolean;
  saveError?: string | null;
  saveSuccess?: string | null;
  onDirtyChange?: (isDirty: boolean) => void;
  onSaveFields?: (values: Record<string, unknown>) => void;
}

export function SectionRenderer({
  section,
  fieldValues,
  caseContext,
  actorContext,
  isSavingFields = false,
  saveError = null,
  saveSuccess = null,
  onDirtyChange,
  onSaveFields,
}: SectionRendererProps) {
  const fields = useMemo(() => section.fields ?? [], [section.fields]);
  const visibleFields = useMemo(
    () => fields.filter((f) => f.currently_visible),
    [fields],
  );
  const hasEditable = visibleFields.some((f) => f.editable_for_current_user);

  if (!section.currently_visible) {
    return null;
  }

  return (
    <InformationCard
      title={section.title}
      description={
        section.description ?? 'Schema-driven fields resolved from configuration v1.1.0.'
      }
    >
      <div className="space-y-4">
        <ContentGrid columns={2}>
          {visibleFields.map((field) => (
            <FieldRenderer
              key={field.field_id}
              field={field}
              value={fieldValues[field.field_id]}
            />
          ))}
        </ContentGrid>

        {onSaveFields && hasEditable ? (
          <div className="border-t border-[var(--cipher-border)] pt-4">
            <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]">
              Edit Authorized Domain Telemetry
            </h4>
            <DynamicFormRenderer
              key={JSON.stringify(fieldValues)}
              fields={fields}
              initialValues={fieldValues}
              caseContext={caseContext}
              actorContext={actorContext}
              isSubmitting={isSavingFields}
              serverError={saveError}
              serverSuccess={saveSuccess}
              onDirtyChange={onDirtyChange}
              onSubmitValues={onSaveFields}
            />
          </div>
        ) : null}
      </div>
    </InformationCard>
  );
}
