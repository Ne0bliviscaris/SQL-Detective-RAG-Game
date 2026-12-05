import pytest

from agent.state_machine.states.analyze_request.validation import (
    validate_source_plan,
)


def test_validate_source_plan_accepts_registered_relationship_chain():
    result = validate_source_plan(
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


def test_validate_source_plan_rejects_unknown_relationship():
    with pytest.raises(ValueError, match="Unknown relationship"):
        validate_source_plan("person", ["person.id->crime_scene_report.id"])
