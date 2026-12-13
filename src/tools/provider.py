import httpx

from reliability import retry_request, retryable_status


MAX_PROVIDER_RETRIES = 1


class ProviderError(RuntimeError):
    def __init__(self, error_type: str, message: str):
        super().__init__(message)
        self.error_type = error_type


def _retryable_provider_error(error: Exception) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return retryable_status(error.response.status_code)
    return isinstance(error, (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError))


def get_json(get, url: str, *, params: dict, timeout: float, provider: str, component: str) -> dict:
    """Fetch a JSON object with bounded retries for read-only lookups."""
    def send(attempt_timeout: float):
        response = get(url, params=params, timeout=attempt_timeout)
        response.raise_for_status()
        return response

    try:
        response = retry_request(
            send, timeout=timeout, max_retries=MAX_PROVIDER_RETRIES, retryable=_retryable_provider_error,
            component=component,
        )
    except httpx.TimeoutException:
        raise ProviderError("provider_timeout", f"{provider} timed out.") from None
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        if status in (401, 403):
            raise ProviderError("provider_authentication", f"{provider} rejected authorization.") from None
        if status == 429:
            raise ProviderError("provider_rate_limit", f"{provider} rate limit reached.") from None
        raise ProviderError("provider_http_error", f"{provider} returned HTTP {status}.") from None
    except httpx.RequestError:
        raise ProviderError("provider_connection", f"Unable to reach {provider}.") from None

    try:
        data = response.json()
    except (ValueError, RecursionError):
        raise ProviderError("invalid_provider_response", f"{provider} returned invalid JSON.") from None
    if not isinstance(data, dict):
        raise ProviderError("invalid_provider_response", f"{provider} did not return a JSON object.")
    return data
