from pathlib import Path
import sqlite3
from typing import Any

from agent.state_machine.states.analyze_request.data_model import ValidatedQuerySources
from agent.state_machine.states.analyze_request.validation import (
    get_relationship_catalog,
    get_usable_tables,
)
from agent.state_machine.states.plan_and_validate_query.data_model import (
    BuiltQuery,
    QueryPredicate,
    QuerySpec,
)
from src.settings import DB_FILE

MAX_RESULT_ROWS = 100


def build_query(
    query_spec: QuerySpec,
    query_sources: ValidatedQuerySources,
) -> BuiltQuery:
    """Build parameterized SELECT SQL from a validated query specification."""
    column_types = _get_column_types(query_sources)
    selected_columns = [_parse_column(column, column_types) for column in query_spec.select]
    predicates = [
        _parse_predicate(predicate, column_types)
        for predicate in query_spec.where
    ]
    order_columns = [_parse_column(order.column, column_types) for order in query_spec.order_by]
    result_limit = _validate_limit(query_spec.semantic_limit)

    select_sql = ", ".join(
        f'{_qualified_column(table, column)} AS "{table}__{column}"'
        for table, column in selected_columns
    )
    join_sql = _build_join_sql(query_sources)
    parameters: list[Any] = []
    where_parts = []

    for table, column, predicate in predicates:
        clause, predicate_parameters = _build_predicate_sql(table, column, predicate)
        where_parts.append(clause)
        parameters.extend(predicate_parameters)

    where_sql = f" WHERE {' AND '.join(where_parts)}" if where_parts else ""
    order_sql = ""
    if query_spec.order_by:
        order_parts = [
            f"{_qualified_column(table, column)} {order.direction}"
            for (table, column), order in zip(order_columns, query_spec.order_by)
        ]
        order_sql = f" ORDER BY {', '.join(order_parts)}"

    sql = (
        f"SELECT {select_sql} "
        f"FROM {_quote_identifier(query_sources.base_table)}"
        f"{join_sql}{where_sql}{order_sql} LIMIT ?"
    )
    return BuiltQuery(
        sql=sql,
        parameters=[*parameters, result_limit],
        result_limit=result_limit,
    )


def validate_built_query(built_query: BuiltQuery, query_sources: ValidatedQuerySources) -> None:
    """Compile approved SQL read-only and verify it uses the expected sources."""
    if not built_query.sql.startswith("SELECT "):
        raise ValueError("Only SELECT statements are allowed.")
    if ";" in built_query.sql:
        raise ValueError("Only one SQL statement is allowed.")
    if "solution" in query_sources.tables:
        raise ValueError("The solution table is not allowed.")

    database_path = Path(DB_FILE).resolve()
    connection = sqlite3.connect(f"{database_path.as_uri()}?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only = ON")
        connection.execute(
            f"EXPLAIN QUERY PLAN {built_query.sql}",
            built_query.parameters,
        ).fetchall()
    finally:
        connection.close()


def _get_column_types(query_sources: ValidatedQuerySources) -> dict[str, str]:
    schema_by_name = {table["table_name"]: table for table in get_usable_tables()}
    column_types = {}
    for table_name in query_sources.tables:
        table = schema_by_name.get(table_name)
        if table is None:
            raise ValueError(f"Source table is not allowed: {table_name}")
        for column in table["columns"]:
            column_types[f"{table_name}.{column['name']}"] = column["type"]
    return column_types


def _parse_column(column_name: str, column_types: dict[str, str]) -> tuple[str, str]:
    if column_name not in column_types:
        raise ValueError(f"Unknown source column: {column_name}")
    return tuple(column_name.split(".", maxsplit=1))


def _parse_predicate(
    predicate: QueryPredicate,
    column_types: dict[str, str],
) -> tuple[str, str, QueryPredicate]:
    table, column = _parse_column(predicate.column, column_types)
    column_type = column_types[predicate.column]
    values = predicate.value if isinstance(predicate.value, list) else [predicate.value]
    if predicate.operator not in {"IS NULL", "IS NOT NULL"}:
        for value in values:
            if column_type == "INTEGER" and (not isinstance(value, int) or isinstance(value, bool)):
                raise ValueError(f"{predicate.column} requires integer values.")
            if column_type == "TEXT" and not isinstance(value, str):
                raise ValueError(f"{predicate.column} requires text values.")
    return table, column, predicate


def _build_predicate_sql(
    table: str,
    column: str,
    predicate: QueryPredicate,
) -> tuple[str, list[Any]]:
    qualified_column = _qualified_column(table, column)
    if predicate.operator in {"IS NULL", "IS NOT NULL"}:
        return f"{qualified_column} {predicate.operator}", []
    if predicate.operator == "IN":
        values = predicate.value
        if not isinstance(values, list):
            raise ValueError("IN values must be a list.")
        placeholders = ", ".join("?" for _ in values)
        return f"{qualified_column} IN ({placeholders})", values
    return f"{qualified_column} {predicate.operator} ?", [predicate.value]


def _build_join_sql(query_sources: ValidatedQuerySources) -> str:
    catalog = get_relationship_catalog()
    joined_tables = {query_sources.base_table}
    joins = []
    for relationship_id in query_sources.relationship_ids:
        relationship = catalog[relationship_id]
        left_table = relationship["left_table"]
        right_table = relationship["right_table"]
        if left_table in joined_tables and right_table not in joined_tables:
            new_table = right_table
        elif right_table in joined_tables and left_table not in joined_tables:
            new_table = left_table
        else:
            raise ValueError(f"Relationship cannot extend the join path: {relationship_id}")

        joins.append(
            f" JOIN {_quote_identifier(new_table)} ON "
            f"{_qualified_column(left_table, relationship['left_column'])} = "
            f"{_qualified_column(right_table, relationship['right_column'])}"
        )
        joined_tables.add(new_table)

    if joined_tables != set(query_sources.tables):
        raise ValueError("The relationship path does not reach all selected tables.")
    return "".join(joins)


def _validate_limit(semantic_limit: int | None) -> int:
    result_limit = semantic_limit or MAX_RESULT_ROWS
    if result_limit > MAX_RESULT_ROWS:
        raise ValueError(f"Result limit cannot exceed {MAX_RESULT_ROWS}.")
    return result_limit


def _qualified_column(table: str, column: str) -> str:
    return f"{_quote_identifier(table)}.{_quote_identifier(column)}"


def _quote_identifier(identifier: str) -> str:
    return f'"{identifier}"'
