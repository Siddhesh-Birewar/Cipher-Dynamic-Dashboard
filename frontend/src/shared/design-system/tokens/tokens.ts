export const colorTokens = {
  background: {
    cssVar: '--cipher-bg',
    hex: '#0D131B',
    usage: 'Primary application canvas',
  },
  surface: {
    cssVar: '--cipher-surface',
    hex: '#18232F',
    usage: 'Cards, panels, sidebar, table containers',
  },
  elevatedSurface: {
    cssVar: '--cipher-surface-elevated',
    hex: '#202D3A',
    usage: 'Headers, dialogs, dropdowns, active rows',
  },
  border: {
    cssVar: '--cipher-border',
    hex: '#293645',
    usage: 'Hairline structural dividers & card borders',
  },
  borderStrong: {
    cssVar: '--cipher-border-strong',
    hex: '#4B5E75',
    usage: 'Interactive input & control boundaries (contrast >= 3:1 on surface)',
  },
  primaryAccent: {
    cssVar: '--cipher-accent',
    hex: '#D8B67C',
    usage: 'Primary actions, active navigation, focus rings',
  },
  textPrimary: {
    cssVar: '--cipher-text-primary',
    hex: '#E4EAF2',
    usage: 'Primary headings, body copy, table values',
  },
  textSecondary: {
    cssVar: '--cipher-text-secondary',
    hex: '#95A6B8',
    usage: 'Field labels, metadata, timestamps',
  },
  critical: {
    cssVar: '--cipher-critical',
    hex: '#F17D85',
    usage: 'Emergency alerts, SLA breach, critical severity, errors',
  },
  warning: {
    cssVar: '--cipher-warning',
    hex: '#D8B67C',
    usage: 'SLA at-risk, human review required, limited prediction',
  },
  success: {
    cssVar: '--cipher-success',
    hex: '#67C3A4',
    usage: 'Resolved cases, SLA on-track, verified evidence',
  },
  info: {
    cssVar: '--cipher-info',
    hex: '#76A8E5',
    usage: 'Informational notices, in-progress states, AI advisory tags',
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
