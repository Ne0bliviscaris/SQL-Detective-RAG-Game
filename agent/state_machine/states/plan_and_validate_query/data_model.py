from typing import Literal

from pydantic import BaseModel, Field, model_validator

QueryValue = str | int | float


class QueryPredicate(BaseModel):
    """Describe one parameterized WHERE condition."""

    column: str
    operator: Literal["=", "!=", "<", "<=", ">", ">=", "LIKE", "IN", "IS NULL", "IS NOT NULL"]
    value: QueryValue | list[QueryValue] | None = None

    @model_validator(mode="after")
    def validate_value_for_operator(self) -> "QueryPredicate":
        if self.operator in {"IS NULL", "IS NOT NULL"}:
            if self.value is not None:
                raise ValueError("NULL operators cannot have a value.")
        elif self.operator == "IN":
            if not isinstance(self.value, list) or not self.value:
                raise ValueError("IN requires a non-empty list.")
        elif isinstance(self.value, list) or self.value is None:
            raise ValueError(f"{self.operator} requires one scalar value.")
        return self


class QueryOrder(BaseModel):
    """Describe one ORDER BY clause."""

    column: str
    direction: Literal["ASC", "DESC"] = "ASC"


class QuerySpec(BaseModel):
    """Describe validated SQL clauses without FROM, JOIN, or SQL text."""

    select: list[str] = Field(min_length=1)
    where: list[QueryPredicate] = Field(default_factory=list)
    order_by: list[QueryOrder] = Field(default_factory=list)
    semantic_limit: int | None = Field(default=None, gt=0)


class QueryPlan(BaseModel):
    """Return a ready query specification or a clarification request."""

    status: Literal["ready", "needs_clarification"]
    query_spec: QuerySpec | None = None
    assumptions: list[str] = Field(default_factory=list)
    clarifying_question: str | None = None
    message: str

    @model_validator(mode="after")
    def validate_status_output(self) -> "QueryPlan":
        if self.status == "ready" and self.query_spec is None:
            raise ValueError("A ready plan must contain a query specification.")
        if self.status == "needs_clarification" and not self.clarifying_question:
            raise ValueError("A clarification request must contain a question.")
        return self


class BuiltQuery(BaseModel):
    """Store parameterized SQL approved for execution."""

    sql: str
    parameters: list[QueryValue]
    result_limit: int
