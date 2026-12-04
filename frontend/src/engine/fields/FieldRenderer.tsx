import type { AuthorizedDynamicFieldDescriptor } from '../types';
import { SensitiveDataPlaceholder } from '@/shared/components/grievance';

function isMissingValue(value: unknown): boolean {
  if (value === null || value === undefined) return true;
  if (typeof value === 'string') return value.trim().length === 0;
  if (Array.isArray(value)) return value.length === 0;
  return false;
}

function formatScalarText(value: unknown): string {
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return 'Not provided';
}

export interface FieldRendererProps {
  field: AuthorizedDynamicFieldDescriptor;
  value: unknown;
}

export function FieldRenderer({ field, value }: FieldRendererProps) {
  if (field.is_masked_for_current_user) {
    return (
      <SensitiveDataPlaceholder
        fieldLabel={field.label}
        maskedPreview={value === '[REDACTED]' ? '[REDACTED]' : 'Protected'}
        reason="Restricted behind server-side sensitive clearance policy."
      />
    );
  }

  const renderValue = () => {
    if (isMissingValue(value)) {
      return <span className="italic text-[var(--cipher-text-muted)]">Not provided</span>;
    }

    switch (field.field_type) {
      case 'boolean':
        return (
          <span
            className={
              value === true
                ? 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-warning)]/40 bg-[var(--cipher-warning-subtle)] px-2 py-0.5 text-xs font-semibold text-[var(--cipher-warning)]'
                : 'rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-xs text-[var(--cipher-text-secondary)]'
            }
          >
            {value === true ? 'Yes' : 'No'}
          </span>
        );
      case 'currency': {
        const num = typeof value === 'number' ? value : Number(value);
        const currencyCode = field.validation?.currency_code ?? 'INR';
        if (Number.isFinite(num)) {
          return (
            <span className="font-mono font-semibold text-[var(--cipher-text-primary)]">
              {currencyCode} {num.toLocaleString('en-IN')}
            </span>
          );
        }
        return <span>{formatScalarText(value)}</span>;
      }
      case 'integer':
      case 'decimal': {
        const num = typeof value === 'number' ? value : Number(value);
        return (
          <span className="font-mono text-[var(--cipher-text-primary)]">
            {Number.isFinite(num) ? String(num) : formatScalarText(value)}
          </span>
        );
      }
      case 'multi_select': {
        const items = Array.isArray(value) ? value : [];
        return (
          <div className="flex flex-wrap gap-1.5">
            {items.map((entry) => (
              <span
                key={String(entry)}
                className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border)] bg-[var(--cipher-surface-elevated)] px-2 py-0.5 text-xs text-[var(--cipher-text-primary)]"
              >
                {String(entry)}
              </span>
            ))}
          </div>
        );
      }
      case 'reference_id':
      case 'datetime':
      case 'date':
      case 'readonly':
        return (
          <span className="font-mono text-xs text-[var(--cipher-text-primary)]">
            {formatScalarText(value)}
          </span>
        );
      case 'multiline_text':
        return (
          <p className="whitespace-pre-line text-sm text-[var(--cipher-text-primary)]">
            {formatScalarText(value)}
          </p>
        );
      case 'text':
      case 'enum':
        return (
          <span className="text-sm text-[var(--cipher-text-primary)]">
            {formatScalarText(value)}
          </span>
        );
      default:
        return (
          <span className="text-xs text-[var(--cipher-text-secondary)]">
            Unsupported field type — {formatScalarText(value)}
          </span>
        );
    }
  };

  return (
    <div
      data-field-id={field.field_id}
      className="space-y-1 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-medium text-[var(--cipher-text-secondary)]">
          {field.label}
        </span>
        <div className="flex items-center gap-1.5">
          {field.required ? (
            <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-info)]/35 bg-[var(--cipher-info-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-info)]">
              Required
            </span>
          ) : (
            <span className="text-[10px] uppercase text-[var(--cipher-text-muted)]">
              Optional
            </span>
          )}
          {field.is_verified_only ? (
            <span className="rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-accent)]/40 bg-[var(--cipher-accent-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--cipher-accent)]">
              Officer Verified
            </span>
          ) : null}
        </div>
      </div>
      <div className="pt-0.5">{renderValue()}</div>
      {field.description ? (
        <p className="text-[11px] text-[var(--cipher-text-muted)]">{field.description}</p>
      ) : null}
    </div>
  );
}
