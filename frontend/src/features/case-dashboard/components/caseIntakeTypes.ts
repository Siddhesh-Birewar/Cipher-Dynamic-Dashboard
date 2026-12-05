/**
 * Extract the anonymized complainant reference token from a backend masked contact label
 * such as "Citizen-Demo-0042 (+91-XXXX-XX4210)" without inventing new identity strings.
 */
export function extractAnonymizedCitizenLabel(contactMasked: string): string {
  const trimmed = contactMasked.trim();
  if (!trimmed) {
    return 'Anonymized Citizen Reference';
  }
  const parenIndex = trimmed.indexOf('(');
  if (parenIndex > 0) {
    return trimmed.slice(0, parenIndex).trim();
  }
  return 'Anonymized (Masked Reference)';
}
