export interface FormattedCaseTimestamp {
  utcIso: string;
  localDisplay: string;
  timeZoneLabel: string;
}

const LOCAL_TIMESTAMP_FORMATTER = new Intl.DateTimeFormat(undefined, {
  year: 'numeric',
  month: 'short',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  timeZoneName: 'short',
});

/**
 * Format an ISO-8601 UTC timestamp for dual authoritative UTC + consistent local display.
 */
export function formatCaseTimestamp(
  isoUtc: string | null | undefined,
): FormattedCaseTimestamp {
  if (!isoUtc) {
    return {
      utcIso: 'Unavailable',
      localDisplay: 'Not recorded',
      timeZoneLabel: 'UTC',
    };
  }

  const parsed = new Date(isoUtc);
  if (Number.isNaN(parsed.getTime())) {
    return {
      utcIso: isoUtc,
      localDisplay: isoUtc,
      timeZoneLabel: 'UTC',
    };
  }

  const parts = LOCAL_TIMESTAMP_FORMATTER.formatToParts(parsed);
  const tzPart = parts.find((p) => p.type === 'timeZoneName')?.value ?? 'Local';

  return {
    utcIso: isoUtc,
    localDisplay: LOCAL_TIMESTAMP_FORMATTER.format(parsed),
    timeZoneLabel: tzPart,
  };
}
