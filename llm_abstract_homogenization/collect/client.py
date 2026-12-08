"""Polite, retrying HTTP access to a shared server."""

import logging
import time
from collections.abc import Callable, Mapping

import httpx

logger = logging.getLogger(__name__)

USER_AGENT = "llm-abstract-homogenization (SAN semestral project 2026)"


class FetchError(RuntimeError):
    """A request failed and retrying did not help."""


def create_http_client() -> httpx.Client:
    """Create the HTTP client used against the repository."""
    return httpx.Client(timeout=120.0, headers={"User-Agent": USER_AGENT}, follow_redirects=True)


class PoliteClient:
    """Sequential GET requests with a pause between them and retries on transient errors."""

    def __init__(
        self,
        client: httpx.Client,
        delay: float = 0.5,
        retries: int = 5,
        backoff: float = 5.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Wrap an ``httpx.Client``.

        Args:
            client: Client that performs the requests.
            delay: Pause before every request, in seconds.
            retries: Number of retries after the first failed attempt.
            backoff: Pause before the first retry; it doubles with every further one.
            sleep: Function used for pausing, replaceable in tests.
        """
        self._client = client
        self._delay = delay
        self._retries = retries
        self._backoff = backoff
        self._sleep = sleep

    def get(self, url: str, params: Mapping[str, str | int] | None = None) -> bytes:
        """Return the body of a successful GET request.

        Args:
            url: Address to request.
            params: Query parameters.

        Raises:
            FetchError: On a client error, or when all retries are used up.
        """
        reason = ""
        for attempt in range(self._retries + 1):
            self._sleep(self._delay if attempt == 0 else self._backoff * 2 ** (attempt - 1))
            try:
                response = self._client.get(url, params=params)
            except httpx.TransportError as error:
                reason = f"{type(error).__name__}: {error}"
            else:
                if response.is_success:
                    return response.content
                reason = f"HTTP {response.status_code}"
                if response.status_code != 429 and response.status_code < 500:
                    break
            logger.warning("Request failed (%s), attempt %d of %d", reason, attempt + 1, self._retries + 1)
        raise FetchError(f"GET {url} failed: {reason}")
