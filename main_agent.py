"""Run the SQL Detective state-machine agent."""

from dotenv import load_dotenv

from agent.state_machine.case_state_models import CaseState
from agent.state_machine.controller import StateMachineController


def main() -> None:
    """Run the SQL Detective CLI until the player enters quit."""
    load_dotenv()
    controller = StateMachineController(CaseState())

    while True:
        prompt = (
            f"**{controller.clarification_question}**\n"
            if controller.is_awaiting_clarification
            else "**What would you like to investigate?**\n"
        )
        question = input(prompt).strip()
        if question.lower() in {"quit", "exit"}:
            return

        result = controller.submit_player_input(question)
        if result.message and not controller.is_awaiting_clarification:
            print(result.message)


if __name__ == "__main__":
    main()
