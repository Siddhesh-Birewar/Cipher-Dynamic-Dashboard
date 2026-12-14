import { useSyncExternalStore } from 'react';

const OVERRIDES_STORAGE_KEY = 'cipher.adminNameOverrides.v1';
const CANONICAL_STORAGE_KEY = 'cipher.adminCanonicalNames.v1';
const CHANGE_EVENT = 'cipher:admin-names-changed';

export interface CanonicalPersonaEntry {
  persona_id: string;
  actor_id?: string | null;
  display_name: string;
}

const DEFAULT_CANONICAL_ENTRIES: CanonicalPersonaEntry[] = [
  {
    persona_id: 'DEV_DISTRICT_ADMIN',
    actor_id: 'actor_dev_district_admin',
    display_name: 'A. Deshmukh (Demo District Admin)',
  },
  {
    persona_id: 'DEV_CYBER_ADMIN',
    actor_id: 'actor_dev_cyber_admin',
    display_name: 'R. Kulkarni (Demo Cyber Supervisor)',
  },
  {
    persona_id: 'DEV_FIN_FRAUD_OFFICER',
    actor_id: 'actor_dev_fin_fraud_officer',
    display_name: 'M. Joshi (Demo Financial Fraud Officer)',
  },
  {
    persona_id: 'DEV_WOMEN_SAFETY_OFFICER',
    actor_id: 'actor_dev_women_safety_officer',
    display_name: 'S. Nair (Demo Women Safety Officer)',
  },
  {
    persona_id: 'DEV_CHILD_PROTECTION_OFFICER',
    actor_id: 'actor_dev_child_protection_officer',
    display_name: 'K. Verma (Demo Child Safeguarding Officer)',
  },
  {
    persona_id: 'DEV_GENERAL_ADMIN',
    actor_id: 'actor_dev_general_admin',
    display_name: 'P. Gokhale (Demo General Triage Admin)',
  },
  {
    persona_id: 'DEV_SENSITIVE_REVIEWER',
    actor_id: 'actor_dev_sensitive_reviewer',
    display_name: 'N. Iyer (Demo Sensitive Content Reviewer)',
  },
  {
    persona_id: 'DEV_READONLY_AUDITOR',
    actor_id: 'actor_dev_readonly_auditor',
    display_name: 'V. Sharma (Demo Compliance Auditor)',
  },
  {
    persona_id: 'DEV_INACTIVE_OFFICER',
    actor_id: 'actor_dev_inactive',
    display_name: 'D. Rao (Inactive Demo Account)',
  },
];

let overridesSnapshot: Record<string, string> | null = null;
let canonicalCatalog: Map<
  string,
  { actorId: string | null; displayName: string }
> | null = null;

function readStorageJson(key: string): unknown {
  try {
    if (typeof window === 'undefined') return null;
    const raw = window.localStorage.getItem(key);
    if (!raw) return null;
    return JSON.parse(raw) as unknown;
  } catch {
    return null;
  }
}

function writeStorageJson(key: string, value: unknown): void {
  try {
    if (typeof window === 'undefined') return;
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage unavailability in sandboxed contexts.
  }
}

function ensureCanonicalCatalog(): Map<
  string,
  { actorId: string | null; displayName: string }
> {
  if (canonicalCatalog) return canonicalCatalog;
  const map = new Map<string, { actorId: string | null; displayName: string }>();
  for (const entry of DEFAULT_CANONICAL_ENTRIES) {
    map.set(entry.persona_id, {
      actorId: entry.actor_id ?? null,
      displayName: entry.display_name,
    });
  }
  const stored = readStorageJson(CANONICAL_STORAGE_KEY);
  if (stored && typeof stored === 'object' && !Array.isArray(stored)) {
    for (const rawEntry of Object.values(stored)) {
      if (typeof rawEntry !== 'object' || rawEntry === null) continue;
      const rec = rawEntry as Record<string, unknown>;
      if (typeof rec.persona_id === 'string' && typeof rec.display_name === 'string') {
        const prev = map.get(rec.persona_id);
        map.set(rec.persona_id, {
          actorId:
            typeof rec.actor_id === 'string' ? rec.actor_id : (prev?.actorId ?? null),
          displayName: rec.display_name,
        });
      }
    }
  }
  canonicalCatalog = map;
  return map;
}

function loadOverridesFromStorage(): Record<string, string> {
  const parsed = readStorageJson(OVERRIDES_STORAGE_KEY);
  const clean: Record<string, string> = {};
  if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
    for (const [k, v] of Object.entries(parsed)) {
      if (typeof v === 'string' && v.trim()) {
        clean[k] = v.trim();
      }
    }
  }
  return clean;
}

export function getAdminNameOverrides(): Record<string, string> {
  if (overridesSnapshot === null) {
    overridesSnapshot = loadOverridesFromStorage();
  }
  return overridesSnapshot;
}

function notifySubscribers(nextOverrides: Record<string, string>): void {
  overridesSnapshot = nextOverrides;
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event(CHANGE_EVENT));
  }
}

export function registerCanonicalPersonas(entries: CanonicalPersonaEntry[]): void {
  const catalog = ensureCanonicalCatalog();
  let changed = false;
  for (const entry of entries) {
    if (!entry.persona_id || !entry.display_name.trim()) continue;
    const prev = catalog.get(entry.persona_id);
    const nextActorId = entry.actor_id ?? prev?.actorId ?? null;
    const nextDisplayName = entry.display_name.trim();
    if (!prev || prev.displayName !== nextDisplayName || prev.actorId !== nextActorId) {
      catalog.set(entry.persona_id, {
        actorId: nextActorId,
        displayName: nextDisplayName,
      });
      changed = true;
    }
  }
  if (changed) {
    const serialized: Record<string, CanonicalPersonaEntry> = {};
    for (const [personaId, info] of catalog.entries()) {
      serialized[personaId] = {
        persona_id: personaId,
        actor_id: info.actorId,
        display_name: info.displayName,
      };
    }
    writeStorageJson(CANONICAL_STORAGE_KEY, serialized);
  }
}

export function setAdminNameOverride(personaId: string, newDisplayName: string): void {
  const current = Object.fromEntries(
    Object.entries(getAdminNameOverrides()).filter(([k]) => k !== personaId),
  );
  const trimmed = newDisplayName.trim();
  const canonical = ensureCanonicalCatalog().get(personaId)?.displayName;

  if (trimmed && (!canonical || trimmed !== canonical)) {
    current[personaId] = trimmed;
  }
  writeStorageJson(OVERRIDES_STORAGE_KEY, current);
  notifySubscribers(current);
}

export function resetAdminNameOverride(personaId: string): void {
  const existing = getAdminNameOverrides();
  if (!(personaId in existing)) return;
  const next = Object.fromEntries(
    Object.entries(existing).filter(([k]) => k !== personaId),
  );
  writeStorageJson(OVERRIDES_STORAGE_KEY, next);
  notifySubscribers(next);
}

export function getCanonicalAdministratorName(personaId: string, fallback = ''): string {
  return ensureCanonicalCatalog().get(personaId)?.displayName ?? fallback;
}

function shortPrefix(displayName: string): string {
  const idx = displayName.indexOf(' (');
  return (idx > 0 ? displayName.slice(0, idx) : displayName).trim();
}

function subscribe(listener: () => void): () => void {
  if (typeof window === 'undefined') {
    return () => {
      /* noop */
    };
  }
  const onStorage = (ev: StorageEvent) => {
    if (ev.key === null || ev.key === OVERRIDES_STORAGE_KEY) {
      overridesSnapshot = loadOverridesFromStorage();
      listener();
    }
  };
  window.addEventListener(CHANGE_EVENT, listener);
  window.addEventListener('storage', onStorage);
  return () => {
    window.removeEventListener(CHANGE_EVENT, listener);
    window.removeEventListener('storage', onStorage);
  };
}

export function useAdminNameOverrides(): Record<string, string> {
  return useSyncExternalStore(subscribe, getAdminNameOverrides, getAdminNameOverrides);
}

export function resolveAdministratorName(
  rawName: string | null | undefined,
  ref?: { personaId?: string | null; actorId?: string | null },
): string {
  const overrides = getAdminNameOverrides();
  const catalog = ensureCanonicalCatalog();

  const byPersona = ref?.personaId ? overrides[ref.personaId] : undefined;
  if (byPersona) {
    return byPersona;
  }

  if (ref?.actorId) {
    for (const [personaId, info] of catalog.entries()) {
      if (info.actorId === ref.actorId && overrides[personaId]) {
        return overrides[personaId];
      }
    }
  }

  const trimmed = (rawName ?? '').trim();
  if (!trimmed) {
    if (ref?.personaId) {
      return catalog.get(ref.personaId)?.displayName ?? '';
    }
    return '';
  }

  const lowered = trimmed.toLowerCase();
  for (const [personaId, info] of catalog.entries()) {
    const customName = overrides[personaId];
    if (!customName) continue;
    if (info.displayName.toLowerCase() === lowered) {
      return customName;
    }
    const prefix = shortPrefix(info.displayName).toLowerCase();
    if (prefix && prefix === lowered) {
      return customName;
    }
  }

  return trimmed;
}

function escapeRegExp(literal: string): string {
  return literal.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

export function rewriteAdministratorText(text: string | null | undefined): string {
  if (!text) return '';
  const overrides = getAdminNameOverrides();
  const activeEntries = Array.from(ensureCanonicalCatalog().entries()).filter(
    ([personaId]) => Boolean(overrides[personaId]),
  );
  if (activeEntries.length === 0) return text;

  const pairs: Array<{ needle: string; replacement: string; boundaryOnly: boolean }> = [];
  for (const [personaId, info] of activeEntries) {
    const custom = overrides[personaId];
    if (!custom) continue;
    pairs.push({
      needle: info.displayName,
      replacement: custom,
      boundaryOnly: false,
    });
    const prefix = shortPrefix(info.displayName);
    if (prefix && prefix !== info.displayName) {
      pairs.push({
        needle: prefix,
        replacement: custom,
        boundaryOnly: true,
      });
    }
  }

  pairs.sort((a, b) => b.needle.length - a.needle.length);

  let result = text;
  for (const { needle, replacement, boundaryOnly } of pairs) {
    const pattern = boundaryOnly
      ? new RegExp(`(?<![A-Za-z0-9_])${escapeRegExp(needle)}(?![A-Za-z0-9_])`, 'g')
      : new RegExp(escapeRegExp(needle), 'g');
    result = result.replace(pattern, replacement);
  }
  return result;
}
