import re
from collections.abc import Mapping
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_CONDITION_DEPTH = 5
MAX_CONDITION_NODES = 25
MAX_IN_VALUES = 32
_PATH_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z][a-zA-Z0-9_]*){0,4}$")


def _validate_safe_field_path(path: str) -> str:
    if "__" in path or not _PATH_PATTERN.match(path):
        raise ValueError(
            f"Unsupported condition field path '{path}'. Only bounded dotted identifiers "
            "without dunder attributes are allowed."
        )
    return path


class EqCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["eq"]
    field: str
    value: str | int | float | bool | None

    @field_validator("field")
    @classmethod
    def check_field(cls, value: str) -> str:
        return _validate_safe_field_path(value)


class NeqCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["neq"]
    field: str
    value: str | int | float | bool | None

    @field_validator("field")
    @classmethod
    def check_field(cls, value: str) -> str:
        return _validate_safe_field_path(value)


class InCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["in"]
    field: str
    values: list[str | int | float | bool] = Field(min_length=1, max_length=MAX_IN_VALUES)

    @field_validator("field")
    @classmethod
    def check_field(cls, value: str) -> str:
        return _validate_safe_field_path(value)


class ExistsCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["exists"]
    field: str

    @field_validator("field")
    @classmethod
    def check_field(cls, value: str) -> str:
        return _validate_safe_field_path(value)


class AllCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["all"]
    rules: list["ConditionRule"] = Field(min_length=1, max_length=MAX_CONDITION_NODES)


class AnyCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["any"]
    rules: list["ConditionRule"] = Field(min_length=1, max_length=MAX_CONDITION_NODES)


class NotCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["not"]
    rule: "ConditionRule"


ConditionRule = Annotated[
    (
        EqCondition
        | NeqCondition
        | InCondition
        | ExistsCondition
        | AllCondition
        | AnyCondition
        | NotCondition
    ),
    Field(discriminator="op"),
]

AllCondition.model_rebuild()
AnyCondition.model_rebuild()
NotCondition.model_rebuild()


class BoundedConditionValidator(BaseModel):
    """Root wrapper enforcing bounded depth and node counts on parsed condition ASTs."""

    rule: ConditionRule

    @model_validator(mode="after")
    def validate_complexity(self) -> "BoundedConditionValidator":
        total_nodes = _count_and_check_depth(self.rule, depth=1)
        if total_nodes > MAX_CONDITION_NODES:
            raise ValueError(
                f"Condition exceeds maximum allowed node budget ({MAX_CONDITION_NODES})."
            )
        return self


def _count_and_check_depth(node: ConditionRule, depth: int) -> int:
    if depth > MAX_CONDITION_DEPTH:
        raise ValueError(
            f"Condition nesting exceeds maximum allowed depth ({MAX_CONDITION_DEPTH})."
        )
    if isinstance(node, (AllCondition, AnyCondition)):
        return 1 + sum(_count_and_check_depth(child, depth + 1) for child in node.rules)
    if isinstance(node, NotCondition):
        return 1 + _count_and_check_depth(node.rule, depth + 1)
    return 1


def parse_condition_rule(raw: object) -> ConditionRule:
    """Validate and parse an untrusted dict into a bounded ConditionRule AST."""
    parsed = BoundedConditionValidator.model_validate({"rule": raw})
    return parsed.rule


def _resolve_path(context: Mapping[str, Any], field_path: str) -> Any:
    current: Any = context
    for segment in field_path.split("."):
        if isinstance(current, Mapping) and segment in current:
            current = current[segment]
        else:
            return None
    return current


def _is_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return len(value.strip()) > 0
    if isinstance(value, (list, dict, tuple, set)):
        return len(value) > 0
    return True


def _strict_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) != isinstance(right, bool):
        return False
    return bool(left == right)


def evaluate_condition(rule: ConditionRule | None, context: Mapping[str, Any]) -> bool:
    """Safely evaluate a validated declarative AST without eval or dynamic execution."""
    if rule is None:
        return True

    if isinstance(rule, EqCondition):
        return _strict_equal(_resolve_path(context, rule.field), rule.value)
    if isinstance(rule, NeqCondition):
        return not _strict_equal(_resolve_path(context, rule.field), rule.value)
    if isinstance(rule, InCondition):
        actual = _resolve_path(context, rule.field)
        return any(_strict_equal(actual, candidate) for candidate in rule.values)
    if isinstance(rule, ExistsCondition):
        return _is_present(_resolve_path(context, rule.field))
    if isinstance(rule, AllCondition):
        return all(evaluate_condition(child, context) for child in rule.rules)
    if isinstance(rule, AnyCondition):
        return any(evaluate_condition(child, context) for child in rule.rules)
    if isinstance(rule, NotCondition):
        return not evaluate_condition(rule.rule, context)
    return False
