from typing import Any

from src.database.custom_db_schema import DESCRIBED_DB_SCHEMA


def get_usable_tables() -> list[dict[str, Any]]:
    """Return schema entries visible to the investigation agent."""
    return [table for table in DESCRIBED_DB_SCHEMA if table["table_name"] != "solution"]


def get_relationship_catalog() -> dict[str, dict[str, str]]:
    """Build trusted relationship identifiers from the described schema."""
    catalog: dict[str, dict[str, str]] = {}
    for table in get_usable_tables():
        table_name = table["table_name"]
        for relationship in table.get("relationships", []):
            if relationship["type"] == "referenced_by":
                left_table = relationship["source_table"]
                left_column = relationship["source_column"]
                right_table = table_name
                right_column = relationship["target_column"]
            else:
                left_table = table_name
                left_column = relationship["source_column"]
                right_table = relationship["target_table"]
                right_column = relationship["target_column"]

            relationship_id = _relationship_id(
                left_table,
                left_column,
                right_table,
                right_column,
            )
            catalog[relationship_id] = {
                "left_table": left_table,
                "left_column": left_column,
                "right_table": right_table,
                "right_column": right_column,
                "type": relationship["type"],
            }
    return catalog


def validate_query_sources(
    base_table: str,
    relationship_ids: list[str],
) -> dict[str, Any]:
    """Validate tables and confirm that selected relationships form a connected plan."""
    catalog = get_relationship_catalog()
    usable_table_names = {table["table_name"] for table in get_usable_tables()}
    if base_table not in usable_table_names:
        raise ValueError(f"Unknown base table: {base_table}")

    selected_tables = {base_table}
    for relationship_id in relationship_ids:
        relationship = catalog.get(relationship_id)
        if relationship is None:
            raise ValueError(f"Unknown relationship: {relationship_id}")

        left_table = relationship["left_table"]
        right_table = relationship["right_table"]
        if left_table not in selected_tables and right_table not in selected_tables:
            raise ValueError(f"Disconnected relationship: {relationship_id}")
        selected_tables.update({left_table, right_table})

    return {
        "base_table": base_table,
        "relationship_ids": relationship_ids,
        "tables": sorted(selected_tables),
    }


def _relationship_id(
    left_table: str,
    left_column: str,
    right_table: str,
    right_column: str,
) -> str:
    """Create a stable identifier for one registered schema relationship."""
    return f"{left_table}.{left_column}->{right_table}.{right_column}"
