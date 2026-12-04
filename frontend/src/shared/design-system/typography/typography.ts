export const typographyScale = {
  pageTitle: {
    label: 'Page Title',
    className: 'text-xl font-semibold tracking-tight text-[var(--cipher-text-primary)]',
    size: '20px / 1.25rem',
    weight: 600,
    lineHeight: '28px',
  },
  sectionTitle: {
    label: 'Section Header',
    className: 'text-base font-semibold tracking-tight text-[var(--cipher-text-primary)]',
    size: '16px / 1rem',
    weight: 600,
    lineHeight: '24px',
  },
  cardTitle: {
    label: 'Card Title',
    className: 'text-sm font-semibold text-[var(--cipher-text-primary)]',
    size: '14px / 0.875rem',
    weight: 600,
    lineHeight: '20px',
  },
  body: {
    label: 'Body Text',
    className: 'text-sm font-normal text-[var(--cipher-text-primary)]',
    size: '14px / 0.875rem',
    weight: 400,
    lineHeight: '20px',
  },
  bodyMuted: {
    label: 'Secondary / Metadata',
    className: 'text-xs font-normal text-[var(--cipher-text-secondary)]',
    size: '12px / 0.75rem',
    weight: 400,
    lineHeight: '16px',
  },
  overline: {
    label: 'Overline / Table Column',
    className:
      'text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]',
    size: '11px / 0.6875rem',
    weight: 600,
    lineHeight: '16px',
  },
  monoId: {
    label: 'Case Reference / Monospace ID',
    className: 'font-mono text-xs font-medium text-[var(--cipher-text-primary)]',
    size: '12px / 0.75rem',
    weight: 500,
    lineHeight: '16px',
  },
  metricValue: {
    label: 'KPI Metric Value',
    className:
      'text-2xl font-bold tabular-nums tracking-tight text-[var(--cipher-text-primary)]',
    size: '24px / 1.5rem',
    weight: 700,
    lineHeight: '32px',
  },
} as const;
