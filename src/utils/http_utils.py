"""HTTP request utilities for web scraping and API calls"""

import time
from typing import Optional, Dict, Any
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def create_session(
    max_retries: int = 3,
    backoff_factor: float = 0.3,
    user_agent: Optional[str] = None,
) -> requests.Session:
    """
    Create a requests session with retry logic

    Args:
        max_retries: Maximum number of retries
        backoff_factor: Backoff factor for retries
        user_agent: Custom user agent string

    Returns:
        Configured requests session
    """
    session = requests.Session()

    # Configure retry strategy
    retry_strategy = Retry(
        total=max_retries,
        backoff_factor=backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS", "POST"],
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    # Set user agent
    if user_agent:
        session.headers.update({"User-Agent": user_agent})

    return session


def fetch_url(
    url: str,
    session: Optional[requests.Session] = None,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 30,
    delay: float = 0.0,
) -> requests.Response:
    """
    Fetch URL with optional delay and error handling

    Args:
        url: URL to fetch
        session: Requests session (creates new one if None)
        params: Query parameters
        headers: Request headers
        timeout: Request timeout in seconds
        delay: Delay before request in seconds

    Returns:
        Response object

    Raises:
        requests.RequestException: If request fails
    """
    if delay > 0:
        time.sleep(delay)

    if session is None:
        session = create_session()

    response = session.get(
        url,
        params=params,
        headers=headers,
        timeout=timeout,
    )
    response.raise_for_status()

    return response


def fetch_json(
    url: str,
    session: Optional[requests.Session] = None,
    params: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> Any:
    """
    Fetch JSON data from URL

    Args:
        url: URL to fetch
        session: Requests session
        params: Query parameters
        **kwargs: Additional arguments for fetch_url

    Returns:
        Parsed JSON data
    """
    response = fetch_url(url, session=session, params=params, **kwargs)
    return response.json()
