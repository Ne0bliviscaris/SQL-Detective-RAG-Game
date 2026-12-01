from typing import List

from pydantic import BaseModel, Field, field_validator, model_validator

from agent.pipeline.table_choice_agent.prompt import AVAILABLE_TABLE_NAMES


class TableSelectionTurn(BaseModel):
    """One clarification or table-selection response from the agent."""

    message: str = Field(description="Message to show the user in their language.")
    suggestions: List[str] = Field(description="Optional answer choices based only on the supplied schema.")
    selected_tables: List[str] = Field(description="Current candidate tables, using their exact schema names.")
    ready: bool = Field(description="True only when the user's goal and required tables are clear.")

    @field_validator("selected_tables")
    @classmethod
    def validate_selected_tables(cls, tables: List[str]) -> List[str]:
        invalid_tables = set(tables) - AVAILABLE_TABLE_NAMES
        if invalid_tables:
            raise ValueError("Unknown tables: " + ", ".join(sorted(invalid_tables)))
        return tables

    @model_validator(mode="after")
    def validate_ready_selection(self) -> "TableSelectionTurn":
        if self.ready and not self.selected_tables:
            raise ValueError("A ready response must select at least one table.")
        return self
