"""Terminal and HTTP interfaces for the job research agent."""

from fastapi import FastAPI, HTTPException

from app.schemas import ChatRequest, ChatResponse
from app.service import JobResearchService, ServiceError

app = FastAPI(title="AI Job Research Agent", version="0.1.0")
service = JobResearchService()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    try:
        return ChatResponse(response=service.ask(request.message))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except ServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


def run_terminal() -> None:
    print("AI Job Research Agent. Ask a question, or type 'exit' or 'quit' to leave.")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            return
        if message.lower() in {"exit", "quit"}:
            print("Goodbye!")
            return
        if not message:
            print("Please enter a message.")
            continue
        try:
            print(f"Agent: {service.ask(message)}")
        except (ServiceError, ValueError) as exc:
            print(f"Error: {exc}")


if __name__ == "__main__":
    run_terminal()
