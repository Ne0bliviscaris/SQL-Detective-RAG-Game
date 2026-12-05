"""Run the SQL Detective state-machine agent."""

from dotenv import load_dotenv

from agent.state_machine.case_state_models import CaseState
from agent.state_machine.controller import StateMachineController


def main() -> None:
    """Run the SQL Detective CLI until the player enters quit."""
    load_dotenv()
    controller = StateMachineController(CaseState())

    while True:
        question = input("What would you like to investigate?: ").strip()
        if question.lower() in {"quit", "exit"}:
            return

        result = controller.run_player_turn(question)
        if result.message:
            print(result.message)


if __name__ == "__main__":
    main()
