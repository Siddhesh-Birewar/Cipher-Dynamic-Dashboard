export interface FormattedCaseTimestamp {
  /** Concise local date/time without seconds or timezone suffix for scannable surfaces. */
  conciseDisplay: string;
  /** Full local date/time with seconds and zone label for tooltips and technical views. */
  localDisplay: string;
  utcIso: string;
  timeZoneLabel: string;
}

const SHORT_DATE_FMT = new Intl.DateTimeFormat('en-GB', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
});

const FULL_DATE_FMT = new Intl.DateTimeFormat('en-GB', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
  timeZoneName: 'short',
});

export function formatCaseTimestamp(
  iso: string | null | undefined,
  fallback = 'Not recorded',
): FormattedCaseTimestamp {
  if (!iso || typeof iso !== 'string') {
    return {
      conciseDisplay: fallback,
      localDisplay: fallback,
      utcIso: fallback,
      timeZoneLabel: 'Local time',
    };
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return {
      conciseDisplay: iso,
      localDisplay: iso,
      utcIso: iso,
      timeZoneLabel: 'Local time',
    };
  }
  const fullParts = FULL_DATE_FMT.formatToParts(date);
  const tzPart = fullParts.find((part) => part.type === 'timeZoneName')?.value;
  return {
    conciseDisplay: SHORT_DATE_FMT.format(date),
    localDisplay: FULL_DATE_FMT.format(date),
    utcIso: date.toISOString().replace(/\.000Z$/, 'Z'),
    timeZoneLabel: tzPart ?? 'Local time',
  };
}
