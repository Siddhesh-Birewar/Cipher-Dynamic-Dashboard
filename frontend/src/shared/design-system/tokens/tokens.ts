export const colorTokens = {
  background: {
    cssVar: '--cipher-bg',
    hex: '#F8F7F3',
    usage: 'Primary ivory page canvas (--color-ivory)',
  },
  surface: {
    cssVar: '--cipher-surface',
    hex: '#FFFFFF',
    usage: 'Cards, panels, sidebar, table containers (--color-surface)',
  },
  elevatedSurface: {
    cssVar: '--cipher-surface-elevated',
    hex: '#F3F0E9',
    usage: 'Subtle warm stone surfaces, table headers, secondary controls',
  },
  border: {
    cssVar: '--cipher-border',
    hex: '#E8E4DC',
    usage: 'Hairline 1px warm borders across cards and tables (--color-border-warm)',
  },
  borderStrong: {
    cssVar: '--cipher-border-strong',
    hex: '#CFC9BC',
    usage: 'Interactive input & control boundaries (contrast >= 3:1)',
  },
  primaryAccent: {
    cssVar: '--cipher-accent',
    hex: '#17283E',
    usage: 'Primary headings, primary actions, active navigation (--color-navy)',
  },
  brassAccent: {
    cssVar: '--cipher-brass',
    hex: '#B38B52',
    usage: 'Subtle Indian architectural accents, focus highlights (--color-brass)',
  },
  textPrimary: {
    cssVar: '--cipher-text-primary',
    hex: '#17283E',
    usage: 'Primary headings, body copy, table values (--color-navy)',
  },
  textSecondary: {
    cssVar: '--cipher-text-secondary',
    hex: '#556274',
    usage:
      'WCAG AA secondary copy, metadata, timestamps (paired with --color-slate-muted #697586)',
  },
  critical: {
    cssVar: '--cipher-critical',
    hex: '#B94B47',
    usage: 'High priority, SLA breach, validation errors (--color-red-signal)',
  },
  warning: {
    cssVar: '--cipher-warning',
    hex: '#8A5D12',
    usage:
      'WCAG AA human-review, abstention, SLA-at-risk text (paired with --color-amber-muted #C58A25)',
  },
  success: {
    cssVar: '--cipher-success',
    hex: '#287B69',
    usage:
      'Verified/confirmed states, SLA on-track, success feedback (--color-teal-deep)',
  },
  info: {
    cssVar: '--cipher-info',
    hex: '#293D53',
    usage: 'Informational notices, secondary navy accents (--color-navy-secondary)',
  },
} as const;

export const spacingTokens = {
  1: '4px',
  2: '8px',
  3: '12px',
  4: '16px',
  5: '20px',
  6: '24px',
  8: '32px',
} as const;

export const radiusTokens = {
  xs: '2px',
  sm: '4px',
  md: '6px',
  lg: '8px',
} as const;

export const shadowTokens = {
  sm: 'var(--cipher-shadow-sm)',
  md: 'var(--cipher-shadow-md)',
  lg: 'var(--cipher-shadow-lg)',
} as const;

export const motionTokens = {
  fast: 'var(--cipher-duration-fast)',
  normal: 'var(--cipher-duration-normal)',
  easing: 'var(--cipher-ease-standard)',
} as const;

export const layoutTokens = {
  sidebarWidth: '248px',
  sidebarCollapsedWidth: '64px',
  headerHeight: '56px',
  railWidthPx: 60,
  railMobileWidthPx: 48,
  topBarHeightPx: 58,
  profileWidthPx: 244,
  profileCompactWidthPx: 210,
  mainMaxWidthPx: 1180,
  breakpoints: {
    sm: '640px',
    md: '768px',
    lg: '1024px',
    xl: '1280px',
    '2xl': '1536px',
  },
  zIndex: {
    base: 0,
    sticky: 10,
    sidebar: 20,
    header: 30,
    popover: 40,
    modal: 50,
    tooltip: 60,
    toast: 70,
  },
} as const;

export const chartTokens = {
  series: [
    'var(--cipher-chart-1)',
    'var(--cipher-chart-2)',
    'var(--cipher-chart-3)',
    'var(--cipher-chart-4)',
    'var(--cipher-chart-5)',
  ],
  gridStroke: 'var(--cipher-chart-grid)',
  axisText: 'var(--cipher-chart-axis)',
} as const;
