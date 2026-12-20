
from typing import Literal

from openai import OpenAI

from pydantic import BaseModel

from config import Settings, get_settings
from llm_client import (
    InvalidCompletion, ModelServiceError, bounded_model_http_client, explain_error, read_completion, request_completion,
)
from llm_json import StructuredOutputError, ask_structured
from parser import parse_travel_request, check_request
from agent import run_agent, AgentState
from execution_logger import execution_trace, safe_error_type, safe_tool_name, save_execution, trace_event
from reliability import ExecutionDeadline, execution_deadline, remaining_time


EXIT_COMMANDS = {
    "exit",
    "quit",
    "/exit",
    "/quit",
}


class RequestIntent(BaseModel):
    intent: Literal["travel_plan", "general"]


def build_client(settings: Settings) -> OpenAI:

    return OpenAI(
        api_key=settings.api_key,
        base_url=settings.base_url,
        timeout=settings.timeout,
        max_retries=0,
        http_client=bounded_model_http_client(),
    )


def ask_llm(
    client: OpenAI,
    settings: Settings,
    messages: list[dict],
    temperature: float = 0.2,
) -> str:

    response = request_completion(
        client,
        settings,
        messages=messages,
        temperature=temperature,
    )

    content, tool_calls = read_completion(response)
    if not content or not content.strip() or tool_calls:
        raise InvalidCompletion("invalid_structured_response", "Expected nonempty text without tool calls.")

    return content


def classify_request(complete, text: str) -> str:
    trace_event("intent_classification", outcome="started")

    messages = [
        {
            "role": "system",
            "content": (
                "Classify the user's request. "
                "Use travel_plan when the user wants "
                "to create a personalized travel itinerary "
                "or plan a trip. "
                "Use general for other questions, "
                "including general travel information. "
                "Return only a JSON object with "
                "the field intent. "
                "Allowed values: travel_plan, general."
            ),
        },
        {
            "role": "user",
            "content": text,
        },
    ]

    result = ask_structured(
        complete,
        messages,
        RequestIntent,
    )

    trace_event("intent_classification", outcome="success", intent=result.intent)
    return result.intent


def print_execution_summary(state: AgentState) -> None:

    print("\n" + "=" * 50)
    print("AGENT EXECUTION SUMMARY")
    print("=" * 50)

    print(f"Status: {state.status}")
    print(f"Iterations: {state.iterations}")
    print(f"Tool calls: {state.tool_calls}")
    print(f"Places found: {len(state.places)}")
    print(f"Errors: {len(state.errors)}")

    print(
        f"Itinerary attempts: "
        f"{state.itinerary_revisions}"
    )

    print(f"Stop reason: {state.stop_reason}")

    if state.actions:

        print("\nTool execution history:")

        for action in state.actions:

            print(
                f"  {action['call']}. "
                f"{safe_tool_name(action['tool'])} "
                f"-> {action['outcome']}"
            )

            if action.get("error_type"):

                print(
                    f"     Error: "
                    f"{safe_error_type(action['error_type'])}"
                )

    print("=" * 50)


def print_help() -> None:

    print("\n" + "=" * 50)
    print("AI TRAVEL PLANNER - HELP")
    print("=" * 50)

    print("\nRequired information:")
    print("  - Destination")
    print("  - Number of days")
    print("  - Budget and currency")

    print("\nOptional information:")
    print("  - Travel dates")
    print("  - Interests")

    print("\nAvailable tools:")
    print("  1. Search places")
    print("  2. Get weather")
    print("  3. Estimate cost")
    print("  4. Optimize itinerary")

    print("\nExample requests:")
    print("  Plan a 3-day trip to Istanbul for 500 USD.")
    print("  Plan a 5-day trip to Almaty for 200000 KZT.")
    print("  What is an itinerary?")

    print("\nAvailable commands:")
    print("  /help  - Show help")
    print("  /reset - Reset conversation")
    print("  exit   - Close the application")

    print("=" * 50)


def _run_turn(user_input: str, pending: str, client: OpenAI, settings: Settings) -> str:
    with execution_trace():
        state = AgentState(status="failed", stop_reason="unexpected_error")
        phase = "input"
        try:
            text = f"{pending} {user_input}".strip()
            if len(user_input) > 5000 or len(text) > 10000:
                state.stop_reason = "input_too_long"
                trace_event("input_validation", phase=phase, outcome="rejected", error_type=state.stop_reason)
                if len(user_input) > 5000:
                    print("Your message is too long.")
                    return pending
                print("Request is too long. Please start again.")
                return ""

            trace_event("input_validation", phase=phase, outcome="accepted")

            def complete(messages: list[dict]) -> str:
                return ask_llm(client, settings, messages)

            with execution_deadline(settings.request_timeout):
                phase = "classification"
                if pending:
                    intent = "travel_plan"
                    trace_event("intent_classification", outcome="skipped", intent=intent)
                else:
                    intent = classify_request(complete, text)

                request = None
                if intent == "travel_plan":
                    phase = "parsing"
                    partial = parse_travel_request(complete, text)
                    phase = "request"
                    request, question = check_request(partial)
                    remaining_time()
                    if question:
                        state.status = "clarification"
                        state.stop_reason = "clarification_required"
                        trace_event("clarification_required")
                        print(f"\nAgent: {question}")
                        return text
                    if request is None:
                        state.stop_reason = "invalid_trip_request"
                        print("Invalid travel request.")
                        return ""

                phase = "agent"
                state.request = request
                pending = ""
                answer, state = run_agent(client=client, settings=settings, user_text=text, request=request)

            print(f"\nAgent:\n{answer}")
            print_execution_summary(state)
            return ""

        except InvalidCompletion as error:
            state.stop_reason = error.stop_reason
            trace_event("input_validation", phase=phase, outcome="rejected", error_type=state.stop_reason)
            print(f"\nAgent: {error}")
            return ""
        except StructuredOutputError:
            state.stop_reason = "invalid_structured_response"
            trace_event("input_validation", phase=phase, outcome="rejected", error_type=state.stop_reason)
            print("\nAgent: Unable to understand the request. Please try again.")
            return ""
        except ExecutionDeadline:
            state.stop_reason = "request_deadline"
            trace_event("deadline_exceeded", phase=phase)
            print("\nAgent: The request timed out. Please try again.")
            return pending
        except KeyboardInterrupt:
            state.stop_reason = "cancelled"
            trace_event("user_cancelled", phase=phase)
            print("\nAgent: Request cancelled.")
            return ""
        except ModelServiceError as error:
            state.stop_reason = "llm_error"
            state.errors.append({"tool": "llm", "error_type": error.error_type})
            print(f"\nAgent: {error}")
            return pending
        except Exception as error:
            state.errors.append({"tool": "llm", "error_type": type(error).__name__})
            print(f"\nAgent: {explain_error(error)}")
            return pending
        finally:
            try:
                execution_id = save_execution(state=state, model=settings.model)
                print(f"[Log] Execution saved: {execution_id}")
            except Exception:
                print("[Log] Unable to save execution.")


def main() -> None:

    try:

        settings = get_settings()
        client = build_client(settings)

    except Exception as error:

        print(
            f"Configuration error: "
            f"{type(error).__name__}"
        )

        return

    pending = ""

    print("=" * 50)
    print("AI TRAVEL PLANNER AGENT")
    print("=" * 50)

    print("\nAvailable tools:")
    print("  1. Search Places")
    print("  2. Get Weather")
    print("  3. Estimate Cost")
    print("  4. Optimize Itinerary")

    print("\nExample:")

    print(
        "Plan a 3-day trip to Istanbul "
        "with a budget of 500 USD."
    )

    print("\nCommands: /help, /reset, exit")
    print("=" * 50)

    while True:

        try:

            user_input = input("\nYou: ").strip()

        except (EOFError, KeyboardInterrupt):

            print("\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input.lower() in EXIT_COMMANDS:

            print("Goodbye!")
            break

        if user_input.lower() == "/help":

            print_help()
            continue

        if user_input.lower() == "/reset":

            pending = ""

            print("Conversation reset.")
            continue

        pending = _run_turn(user_input, pending, client, settings)


if __name__ == "__main__":
    main()
