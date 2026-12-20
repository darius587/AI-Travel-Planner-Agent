import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MAX_ITERATIONS = 12
DEFAULT_MAX_TOOL_CALLS = 10
DEFAULT_REQUEST_TIMEOUT = 120.0


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    model: str
    base_url: str = field(repr=False)
    timeout: float
    max_retries: int
    request_timeout: float = DEFAULT_REQUEST_TIMEOUT
    max_iterations: int = DEFAULT_MAX_ITERATIONS
    max_tool_calls: int = DEFAULT_MAX_TOOL_CALLS
    max_consecutive_tool_failures: int = 3

    def __post_init__(self):
        for name, value in (
            ("LLM_TIMEOUT", self.timeout),
            ("AGENT_REQUEST_TIMEOUT", self.request_timeout),
        ):
            if type(value) not in (int, float) or not 0 < value <= 600:
                raise ValueError(f"{name} must be between 0 and 600 seconds, excluding zero.")
        for name, value, minimum, maximum in (
            ("LLM_MAX_RETRIES", self.max_retries, 0, 5),
            ("AGENT_MAX_ITERATIONS", self.max_iterations, 1, DEFAULT_MAX_ITERATIONS),
            ("AGENT_MAX_TOOL_CALLS", self.max_tool_calls, 1, DEFAULT_MAX_TOOL_CALLS),
            ("AGENT_MAX_CONSECUTIVE_TOOL_FAILURES", self.max_consecutive_tool_failures, 1, DEFAULT_MAX_TOOL_CALLS),
        ):
            if type(value) is not int or not minimum <= value <= maximum:
                raise ValueError(f"{name} must be an integer from {minimum} through {maximum}.")


def get_settings() -> Settings:
    api_key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()

    if not api_key:
        raise ValueError("LLM_API_KEY is missing. Check your .env file.")
    if not model:
        raise ValueError("LLM_MODEL is missing. Check your .env file.")

    try:
        timeout = float(os.getenv("LLM_TIMEOUT", "60"))
        max_retries = int(os.getenv("LLM_MAX_RETRIES", "2"))
        request_timeout = float(os.getenv("AGENT_REQUEST_TIMEOUT", str(DEFAULT_REQUEST_TIMEOUT)))
        max_iterations = int(os.getenv("AGENT_MAX_ITERATIONS", str(DEFAULT_MAX_ITERATIONS)))
        max_tool_calls = int(os.getenv("AGENT_MAX_TOOL_CALLS", str(DEFAULT_MAX_TOOL_CALLS)))
        max_consecutive_tool_failures = int(os.getenv("AGENT_MAX_CONSECUTIVE_TOOL_FAILURES", "3"))
    except ValueError:
        raise ValueError(
            "Timeouts must be numbers and execution limits must be integers."
        ) from None

    return Settings(
        api_key=api_key,
        model=model,
        base_url=os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1").strip(),
        timeout=timeout,
        max_retries=max_retries,
        request_timeout=request_timeout,
        max_iterations=max_iterations,
        max_tool_calls=max_tool_calls,
        max_consecutive_tool_failures=max_consecutive_tool_failures,
    )
