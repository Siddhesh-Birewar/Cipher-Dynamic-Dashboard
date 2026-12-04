import type { components } from '@/shared/api/types.generated';

export type CaseDashboardDefinition =
  components['schemas']['CaseDashboardDefinitionResponse'];
export type AuthorizedDashboardSection =
  components['schemas']['AuthorizedDashboardSection'];
export type AuthorizedDynamicFieldDescriptor =
  components['schemas']['AuthorizedDynamicFieldDescriptor'];
export type AuthorizedWidgetDescriptor =
  components['schemas']['AuthorizedWidgetDescriptor'];
export type AuthorizedWorkflowRepresentation =
  components['schemas']['AuthorizedWorkflowRepresentation'];
export type AuthorizedWorkflowStage = components['schemas']['AuthorizedWorkflowStage'];
export type WorkspaceDashboardDefinition =
  components['schemas']['WorkspaceDashboardDefinitionResponse'];
export type DynamicFieldValidationRule = components['schemas']['FieldValidationRule'];
export type ResolutionPredictionContract =
  components['schemas']['ResolutionPredictionContract'];

export type ConditionScalar = string | number | boolean | null;

export type DeclarativeCondition =
  | { op: 'eq'; field: string; value?: ConditionScalar }
  | { op: 'neq'; field: string; value?: ConditionScalar }
  | { op: 'in'; field: string; values: Array<string | number | boolean> }
  | { op: 'exists'; field: string }
  | { op: 'all'; rules: DeclarativeCondition[] }
  | { op: 'any'; rules: DeclarativeCondition[] }
  | { op: 'not'; rule: DeclarativeCondition };

export type ConditionEvaluationContext = Record<string, unknown>;
