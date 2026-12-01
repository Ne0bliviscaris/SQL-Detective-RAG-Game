from agent.pipeline.table_choice_agent.prompt import AVAILABLE_TABLE_NAMES


def test_prompt_excludes_internal_solution_table():
    assert "solution" not in AVAILABLE_TABLE_NAMES
