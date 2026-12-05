from typing import Literal

from pydantic import BaseModel, Field, model_validator


class AnalyzedRequest(BaseModel):
    """Describe the player intent and the proposed database sources."""

    status: Literal["ready", "needs_clarification"]
    intent: str = Field(description="A concise summary of what the player wants to learn.")
    requested_facts: list[str]
    assumptions: list[str]
    missing_information: list[str]
    base_table: str | None = None
    relationship_ids: list[str] = Field(default_factory=list)
    clarifying_question: str | None = None
    message: str

    @model_validator(mode="after")
    def validate_status_output(self) -> "AnalyzedRequest":
        if self.status == "ready" and not self.base_table:
            raise ValueError("A ready request must select a base table.")
        if self.status == "needs_clarification" and not self.clarifying_question:
            raise ValueError("A clarification request must contain a question.")
        return self


class ValidatedSourcePlan(BaseModel):
    """Store trusted table and relationship instructions after schema validation."""

    base_table: str
    relationship_ids: list[str]
    tables: list[str]
