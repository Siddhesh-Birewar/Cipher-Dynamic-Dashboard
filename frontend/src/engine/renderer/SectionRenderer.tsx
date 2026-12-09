import { useMemo, useState } from 'react';
import { Pencil } from 'lucide-react';
import { FieldRenderer } from '../fields';
import { DynamicFormRenderer } from '../forms';
import type { AuthorizedDashboardSection } from '../types';
import { EditorialDrawer } from '@/shared/components/editorial';
import { Button } from '@/shared/components/ui';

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

function isFieldMissing(value: unknown): boolean {
  if (value === null || value === undefined) return true;
  if (typeof value === 'string') return value.trim().length === 0;
  if (Array.isArray(value)) return value.length === 0;
  return false;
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
  const [editDrawerOpen, setEditDrawerOpen] = useState(false);

  const fields = useMemo(() => section.fields ?? [], [section.fields]);
  const visibleFields = useMemo(
    () => fields.filter((f) => f.currently_visible),
    [fields],
  );
  const hasEditable = visibleFields.some((f) => f.editable_for_current_user);

  const primaryFields = useMemo(
    () =>
      visibleFields.filter(
        (f) =>
          f.required ||
          f.is_masked_for_current_user ||
          !isFieldMissing(fieldValues[f.field_id]),
      ),
    [visibleFields, fieldValues],
  );

  const emptyOptionalFields = useMemo(
    () =>
      visibleFields.filter(
        (f) =>
          !f.required &&
          !f.is_masked_for_current_user &&
          isFieldMissing(fieldValues[f.field_id]),
      ),
    [visibleFields, fieldValues],
  );

  if (!section.currently_visible) {
    return null;
  }

  function handleDrawerOpenChange(nextOpen: boolean) {
    if (!nextOpen) {
      onDirtyChange?.(false);
    }
    setEditDrawerOpen(nextOpen);
  }

  return (
    <section
      aria-labelledby={`sec-${section.section_id}`}
      className="space-y-3 border-b border-[var(--cipher-editorial-line)] pb-5 last:border-b-0"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="min-w-0 space-y-0.5">
          <h3
            id={`sec-${section.section_id}`}
            className="text-sm font-semibold text-[var(--cipher-text-primary)]"
          >
            {section.title}
          </h3>
          {section.description ? (
            <p className="text-xs text-[var(--cipher-text-secondary)]">
              {section.description}
            </p>
          ) : null}
        </div>
        {onSaveFields && hasEditable ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setEditDrawerOpen(true);
            }}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            Edit details
          </Button>
        ) : null}
      </div>

      {primaryFields.length > 0 ? (
        <div className="grid grid-cols-1 gap-x-8 md:grid-cols-2">
          {primaryFields.map((field) => (
            <FieldRenderer
              key={field.field_id}
              field={field}
              value={fieldValues[field.field_id]}
            />
          ))}
        </div>
      ) : null}

      {emptyOptionalFields.length > 0 ? (
        <details className="pt-1">
          <summary className="cursor-pointer select-none text-xs font-medium text-[var(--cipher-text-muted)] hover:text-[var(--cipher-text-primary)]">
            {String(emptyOptionalFields.length)} optional field
            {emptyOptionalFields.length === 1 ? '' : 's'} not recorded
          </summary>
          <div className="mt-2 grid grid-cols-1 gap-x-8 border-t border-[var(--cipher-editorial-row)] pt-1 md:grid-cols-2">
            {emptyOptionalFields.map((field) => (
              <FieldRenderer
                key={field.field_id}
                field={field}
                value={fieldValues[field.field_id]}
              />
            ))}
          </div>
        </details>
      ) : null}

      {onSaveFields && hasEditable ? (
        <EditorialDrawer
          open={editDrawerOpen}
          onOpenChange={handleDrawerOpenChange}
          title={`Edit ${section.title}`}
          description="Modify authorized category fields. Officer-verified controls enforce server clearance."
        >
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
        </EditorialDrawer>
      ) : null}
    </section>
  );
}
