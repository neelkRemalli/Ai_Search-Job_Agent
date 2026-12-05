"""Independent terminal entry point for the AI Job Research Agent."""

from app.service import ServiceError, run_agent


def main() -> None:
    """Read requests from the terminal and display the agent's replies."""

    print("AI Job Research Agent")
    print("Type 'exit' or 'quit' to stop.\n")

    while True:
        try:
            user_request = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if user_request.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break

        if not user_request:
            continue

        try:
            answer = run_agent(user_request)
        except ServiceError as exc:
            print(f"\nError: {exc}\n")
        else:
            print(f"\nAgent: {answer}\n")


if __name__ == "__main__":
    main()
