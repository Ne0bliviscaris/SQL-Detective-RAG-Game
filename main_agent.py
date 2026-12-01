"""Separate, experiemntal approach, uses agent/ folder and DeepInfra's OpenAI-compatible API to select database tables for a user request. Uses gemma-4-26B-A4B-it model."""

from dotenv import load_dotenv

from agent.pipeline.pipeline_table_choice_agent import table_choice_agent


def main():
    load_dotenv()
    selected_tables = table_choice_agent()
    print("\n\nFinal selected tables:", selected_tables)


if __name__ == "__main__":
    main()
