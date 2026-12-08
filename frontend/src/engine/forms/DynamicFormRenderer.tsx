import { type SyntheticEvent, useMemo, useState } from 'react';
import { CheckCircle2, ShieldAlert } from 'lucide-react';
import { evaluateCondition } from '../conditions';
import type { AuthorizedDynamicFieldDescriptor } from '../types';
import {
  Button,
  Checkbox,
  Input,
  Label,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Switch,
  Textarea,
} from '@/shared/components/ui';

export interface DynamicFormRendererProps {
  fields: AuthorizedDynamicFieldDescriptor[];
  initialValues: Record<string, unknown>;
  caseContext: Record<string, unknown>;
  actorContext: Record<string, unknown>;
  isSubmitting?: boolean;
  serverError?: string | null;
  serverSuccess?: string | null;
  onDirtyChange?: (isDirty: boolean) => void;
  onSubmitValues: (values: Record<string, unknown>) => void;
}

function toInputText(value: unknown): string {
  if (typeof value === 'string') return value;
  if (typeof value === 'number') return String(value);
  return '';
}

function validateFieldDraft(
  field: AuthorizedDynamicFieldDescriptor,
  rawVal: unknown,
): string | null {
  const isEmpty =
    rawVal === null ||
    rawVal === undefined ||
    rawVal === '' ||
    (Array.isArray(rawVal) && rawVal.length === 0);

  if (isEmpty) {
    return field.required ? `${field.label} is required.` : null;
  }

  const rules = field.validation;
  if (
    (field.field_type === 'text' ||
      field.field_type === 'multiline_text' ||
      field.field_type === 'reference_id') &&
    typeof rawVal === 'string'
  ) {
    const trimmed = rawVal.trim();
    if (rules?.min_length != null && trimmed.length < rules.min_length) {
      return `${field.label} must be at least ${String(rules.min_length)} characters.`;
    }
    if (rules?.max_length != null && trimmed.length > rules.max_length) {
      return `${field.label} must be at most ${String(rules.max_length)} characters.`;
    }
  }

  if (
    field.field_type === 'integer' ||
    field.field_type === 'decimal' ||
    field.field_type === 'currency'
  ) {
    const parsed = Number(rawVal);
    if (!Number.isFinite(parsed)) {
      return `${field.label} must be a valid number.`;
    }
    if (field.field_type === 'integer' && !Number.isInteger(parsed)) {
      return `${field.label} must be a whole number.`;
    }
    if (rules?.min_value != null && parsed < rules.min_value) {
      return `${field.label} must be at least ${String(rules.min_value)}.`;
    }
    if (rules?.max_value != null && parsed > rules.max_value) {
      return `${field.label} must be at most ${String(rules.max_value)}.`;
    }
  }

  if (
    field.field_type === 'enum' &&
    typeof rawVal === 'string' &&
    field.allowed_values &&
    field.allowed_values.length > 0 &&
    !field.allowed_values.includes(rawVal)
  ) {
    return `${field.label} has an unsupported option.`;
  }

  return null;
}

export function DynamicFormRenderer({
  fields,
  initialValues,
  caseContext,
  actorContext,
  isSubmitting = false,
  serverError = null,
  serverSuccess = null,
  onDirtyChange,
  onSubmitValues,
}: DynamicFormRendererProps) {
  const [draft, setDraft] = useState<Record<string, unknown>>(() => ({
    ...initialValues,
  }));
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const liveEvalContext = useMemo(
    () => ({
      case: caseContext,
      dynamic_fields: draft,
      actor: actorContext,
    }),
    [actorContext, caseContext, draft],
  );

  const visibleFields = useMemo(
    () =>
      fields.filter((f) => {
        if (!f.currently_visible && !f.visibility_condition) {
          return false;
        }
        return evaluateCondition(f.visibility_condition ?? null, liveEvalContext);
      }),
    [fields, liveEvalContext],
  );

  const editableVisibleFields = visibleFields.filter((f) => f.editable_for_current_user);

  if (editableVisibleFields.length === 0) {
    return (
      <div className="flex items-start gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3 text-xs text-[var(--cipher-text-secondary)]">
        <ShieldAlert
          className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cipher-info)]"
          aria-hidden="true"
        />
        <span>
          No editable domain fields are permitted for your active role or this
          configuration.
        </span>
      </div>
    );
  }

  function handleFieldChange(fieldId: string, nextVal: unknown) {
    setDraft((prev) => ({ ...prev, [fieldId]: nextVal }));
    onDirtyChange?.(true);
    setFieldErrors((prev) => {
      if (!(fieldId in prev)) return prev;
      return Object.fromEntries(Object.entries(prev).filter(([key]) => key !== fieldId));
    });
  }

  function handleSubmit(event: SyntheticEvent) {
    event.preventDefault();
    const errors: Record<string, string> = {};
    const payload: Record<string, unknown> = {};

    for (const field of editableVisibleFields) {
      const raw = draft[field.field_id];
      const err = validateFieldDraft(field, raw);
      if (err) {
        errors[field.field_id] = err;
        continue;
      }
      if (
        field.field_type === 'integer' ||
        field.field_type === 'decimal' ||
        field.field_type === 'currency'
      ) {
        payload[field.field_id] =
          raw === '' || raw === null || raw === undefined ? null : Number(raw);
      } else if (field.field_type === 'boolean') {
        payload[field.field_id] = Boolean(raw);
      } else {
        payload[field.field_id] = raw === '' ? null : (raw ?? null);
      }
    }

    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) {
      return;
    }
    onDirtyChange?.(false);
    onSubmitValues(payload);
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {serverSuccess ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-success)]/45 bg-[var(--cipher-success-subtle)] p-2.5 text-xs font-medium text-[var(--cipher-success)]"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{serverSuccess}</span>
        </div>
      ) : null}

      {serverError ? (
        <div
          role="alert"
          className="rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-critical)]/45 bg-[var(--cipher-critical-subtle)] p-2.5 text-xs font-medium text-[var(--cipher-critical)]"
        >
          {serverError}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {editableVisibleFields.map((field) => {
          const val = draft[field.field_id];
          const errMsg = fieldErrors[field.field_id];
          const inputId = `dyn-field-${field.field_id}`;

          return (
            <div
              key={field.field_id}
              className={
                field.field_type === 'multiline_text' ||
                field.field_type === 'multi_select'
                  ? 'space-y-1.5 sm:col-span-2'
                  : 'space-y-1.5'
              }
            >
              <Label htmlFor={inputId}>
                {field.label}
                {field.required ? ' *' : ''}
              </Label>

              {field.field_type === 'boolean' ? (
                <div className="flex h-9 items-center gap-2.5">
                  <Switch
                    id={inputId}
                    aria-label={field.label}
                    checked={Boolean(val)}
                    onCheckedChange={(checked) => {
                      handleFieldChange(field.field_id, checked);
                    }}
                  />
                  <span className="text-xs text-[var(--cipher-text-secondary)]">
                    {val === true ? 'Enabled / Yes' : 'Disabled / No'}
                  </span>
                </div>
              ) : field.field_type === 'enum' ? (
                <Select
                  value={typeof val === 'string' ? val : ''}
                  onValueChange={(nextOption) => {
                    handleFieldChange(field.field_id, nextOption);
                  }}
                >
                  <SelectTrigger id={inputId} aria-label={field.label}>
                    <SelectValue placeholder={`Select ${field.label}`} />
                  </SelectTrigger>
                  <SelectContent>
                    {(field.allowed_values ?? []).map((opt) => (
                      <SelectItem key={opt} value={opt}>
                        {opt}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : field.field_type === 'multi_select' ? (
                <div className="flex flex-wrap gap-3 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-2.5">
                  {(field.allowed_values ?? []).map((opt) => {
                    const selectedList = Array.isArray(val) ? (val as string[]) : [];
                    const isChecked = selectedList.includes(opt);
                    return (
                      <label key={opt} className="flex items-center gap-2 text-xs">
                        <Checkbox
                          checked={isChecked}
                          onCheckedChange={(checked) => {
                            const nextList = checked
                              ? [...selectedList, opt]
                              : selectedList.filter((item) => item !== opt);
                            handleFieldChange(field.field_id, nextList);
                          }}
                        />
                        <span>{opt}</span>
                      </label>
                    );
                  })}
                </div>
              ) : field.field_type === 'multiline_text' ? (
                <Textarea
                  id={inputId}
                  value={toInputText(val)}
                  onChange={(e) => {
                    handleFieldChange(field.field_id, e.target.value);
                  }}
                />
              ) : field.field_type === 'integer' ||
                field.field_type === 'decimal' ||
                field.field_type === 'currency' ? (
                <Input
                  id={inputId}
                  type="number"
                  step={field.field_type === 'integer' ? '1' : '0.01'}
                  value={toInputText(val)}
                  onChange={(e) => {
                    handleFieldChange(field.field_id, e.target.value);
                  }}
                />
              ) : field.field_type === 'date' ? (
                <Input
                  id={inputId}
                  type="date"
                  value={toInputText(val)}
                  onChange={(e) => {
                    handleFieldChange(field.field_id, e.target.value);
                  }}
                />
              ) : (
                <Input
                  id={inputId}
                  type="text"
                  value={toInputText(val)}
                  onChange={(e) => {
                    handleFieldChange(field.field_id, e.target.value);
                  }}
                />
              )}

              {errMsg ? (
                <p role="alert" className="text-xs text-[var(--cipher-critical)]">
                  {errMsg}
                </p>
              ) : null}
            </div>
          );
        })}
      </div>

      <Button type="submit" size="sm" disabled={isSubmitting}>
        {isSubmitting ? 'Saving Case Fields...' : 'Save Domain Fields'}
      </Button>
    </form>
  );
}
