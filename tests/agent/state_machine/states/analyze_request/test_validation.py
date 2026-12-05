import pytest

from agent.state_machine.states.analyze_request.validation import (
    validate_query_sources,
)


def test_validate_query_sources_accepts_registered_relationship_chain():
    result = validate_query_sources(
        "get_fit_now_check_in",
        [
            "get_fit_now_check_in.membership_id->get_fit_now_member.id",
            "get_fit_now_member.person_id->person.id",
        ],
    )

    assert result["tables"] == [
        "get_fit_now_check_in",
        "get_fit_now_member",
        "person",
    ]


def test_validate_query_sources_rejects_unknown_relationship():
    with pytest.raises(ValueError, match="Unknown relationship"):
        validate_query_sources("person", ["person.id->crime_scene_report.id"])
