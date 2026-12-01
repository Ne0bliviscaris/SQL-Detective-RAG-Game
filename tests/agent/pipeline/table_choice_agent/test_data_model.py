import pytest

from agent.pipeline.table_choice_agent.data_model import TableSelectionTurn


def test_validate_selected_tables_rejects_tables_not_in_the_usable_schema():
    with pytest.raises(ValueError, match="Unknown tables: solution"):
        TableSelectionTurn(
            message="Gotowe",
            suggestions=[],
            selected_tables=["solution"],
            ready=True,
        )


def test_validate_ready_selection_requires_at_least_one_table():
    with pytest.raises(ValueError, match="must select at least one table"):
        TableSelectionTurn(
            message="Gotowe",
            suggestions=[],
            selected_tables=[],
            ready=True,
        )
