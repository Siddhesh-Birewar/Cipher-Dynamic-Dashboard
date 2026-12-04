import type { ConditionEvaluationContext, DeclarativeCondition } from '../types';

export const MAX_CONDITION_DEPTH = 5;
export const MAX_CONDITION_NODES = 25;

const SAFE_PATH_REGEX = /^[a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z][a-zA-Z0-9_]*){0,4}$/;

function resolveSafePath(
  context: ConditionEvaluationContext,
  fieldPath: string,
): unknown {
  if (fieldPath.includes('__') || !SAFE_PATH_REGEX.test(fieldPath)) {
    return null;
  }
  let current: unknown = context;
  for (const segment of fieldPath.split('.')) {
    if (
      typeof current === 'object' &&
      current !== null &&
      Object.prototype.hasOwnProperty.call(current, segment)
    ) {
      current = (current as Record<string, unknown>)[segment];
    } else {
      return null;
    }
  }
  return current === undefined ? null : current;
}

function isValuePresent(value: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (typeof value === 'string') return value.trim().length > 0;
  if (Array.isArray(value)) return value.length > 0;
  if (typeof value === 'object') return Object.keys(value).length > 0;
  return true;
}

function isWithinLimits(
  node: unknown,
  depth: number,
  budget: { count: number },
): boolean {
  if (!node || typeof node !== 'object' || depth > MAX_CONDITION_DEPTH) {
    return false;
  }
  budget.count += 1;
  if (budget.count > MAX_CONDITION_NODES) {
    return false;
  }
  const typed = node as { op?: unknown; rule?: unknown; rules?: unknown };
  if (typed.op === 'not') {
    return isWithinLimits(typed.rule, depth + 1, budget);
  }
  if (typed.op === 'all' || typed.op === 'any') {
    return (
      Array.isArray(typed.rules) &&
      typed.rules.every((child) => isWithinLimits(child, depth + 1, budget))
    );
  }
  return ['eq', 'neq', 'in', 'exists'].includes(String(typed.op));
}

function evaluateNode(
  node: DeclarativeCondition,
  context: ConditionEvaluationContext,
): boolean {
  switch (node.op) {
    case 'eq':
      return resolveSafePath(context, node.field) === (node.value ?? null);
    case 'neq':
      return resolveSafePath(context, node.field) !== (node.value ?? null);
    case 'in':
      return (
        Array.isArray(node.values) &&
        node.values.includes(
          resolveSafePath(context, node.field) as string | number | boolean,
        )
      );
    case 'exists':
      return isValuePresent(resolveSafePath(context, node.field));
    case 'all':
      return (
        Array.isArray(node.rules) &&
        node.rules.every((child) => evaluateNode(child, context))
      );
    case 'any':
      return (
        Array.isArray(node.rules) &&
        node.rules.some((child) => evaluateNode(child, context))
      );
    case 'not':
      return !evaluateNode(node.rule, context);
    default:
      return false;
  }
}

/**
 * Bounded, eval-free client condition evaluator for presentation visibility.
 * Server-side authorization always remains authoritative.
 */
export function evaluateCondition(
  condition: DeclarativeCondition | Record<string, unknown> | null | undefined,
  context: ConditionEvaluationContext,
): boolean {
  if (!condition || typeof condition !== 'object') {
    return true;
  }
  if (!isWithinLimits(condition, 1, { count: 0 })) {
    return false;
  }
  return evaluateNode(condition as DeclarativeCondition, context);
}
