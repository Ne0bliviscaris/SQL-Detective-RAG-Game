from typing import Literal

from pydantic import BaseModel, Field, model_validator


class AnalyzedRequest(BaseModel):
    """Describe the player intent and the proposed database sources."""

    status: Literal["ready", "needs_clarification"]
    intent: str = Field(description="A concise summary of what the player wants to learn.")
    requested_facts: list[str]  # facts player is looking for
    assumptions: list[str]  # what we assume to be true
    ignored_context: list[str] = Field(default_factory=list)
    missing_information: list[str]  # info we lack
    base_table: str | None = None  # main table to query
    relationship_ids: list[str] = Field(default_factory=list)  # related tables for join
    clarifying_question: str | None = None  # question to ask for clarity
    message: str  # LLM message returned to user

    @model_validator(mode="after")
    def validate_status_output(self) -> "AnalyzedRequest":
        if self.status == "ready" and not self.base_table:
            raise ValueError("A ready request must select a base table.")
        if self.status == "needs_clarification" and not self.clarifying_question:
            raise ValueError("A clarification request must contain a question.")
        return self


class ValidatedQuerySources(BaseModel):
    """Store trusted table and relationship instructions after schema validation.

    Result of PLAN_AND_VALIDATE_QUERY step."""

    base_table: str  # main table to query
    relationship_ids: list[str]  # related tables for join
    tables: list[str]  # all tables involved
