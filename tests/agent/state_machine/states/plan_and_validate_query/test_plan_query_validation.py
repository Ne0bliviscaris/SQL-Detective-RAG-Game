import pytest

from agent.state_machine.states.analyze_request.data_model import ValidatedQuerySources
from agent.state_machine.states.plan_and_validate_query.data_model import (
    QueryOrder,
    QueryPredicate,
    QuerySpec,
)
from agent.state_machine.states.plan_and_validate_query.validation import (
    build_query,
    validate_built_query,
)


def test_build_query_uses_parameters_and_validates_with_sqlite():
    query_spec = QuerySpec(
        select=["crime_scene_report.description"],
        where=[
            QueryPredicate(
                column="crime_scene_report.city",
                operator="=",
                value="SQL City",
            ),
            QueryPredicate(
                column="crime_scene_report.crime_type",
                operator="=",
                value="murder",
            ),
        ],
        order_by=[
            QueryOrder(
                column="crime_scene_report.date",
                direction="DESC",
            )
        ],
        semantic_limit=1,
    )
    sources = ValidatedQuerySources(
        base_table="crime_scene_report",
        relationship_ids=[],
        tables=["crime_scene_report"],
    )

    built = build_query(query_spec, sources)
    validate_built_query(built, sources)

    assert built.parameters == ["SQL City", "murder", 1]
    assert "SELECT" in built.sql
    assert "JOIN" not in built.sql
    assert built.sql.endswith("LIMIT ?")


def test_build_query_rejects_unknown_column():
    query_spec = QuerySpec(
        select=["person.not_a_column"],
    )
    sources = ValidatedQuerySources(
        base_table="person",
        relationship_ids=[],
        tables=["person"],
    )

    with pytest.raises(ValueError, match="Unknown source column"):
        build_query(query_spec, sources)


def test_build_query_resolves_join_relationship():
    query_spec = QuerySpec(
        select=["person.name", "drivers_license.car_make"],
        where=[
            QueryPredicate(
                column="drivers_license.car_make",
                operator="=",
                value="Tesla",
            )
        ],
    )
    sources = ValidatedQuerySources(
        base_table="person",
        relationship_ids=["person.license_id->drivers_license.id"],
        tables=["drivers_license", "person"],
    )

    built = build_query(query_spec, sources)
    validate_built_query(built, sources)

    assert 'JOIN "drivers_license"' in built.sql
    assert '"person"."license_id" = "drivers_license"."id"' in built.sql
