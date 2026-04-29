import httpx
import time
import logging
from config import TIMEAHEAD_BASE_URL

log = logging.getLogger(__name__)

# Persistent client — reuses TCP connections across all requests in the process
_client = httpx.Client(timeout=30, follow_redirects=True)


def _auth_headers(api_key: str) -> dict:
    return {"Authorization": f"AgentToken {api_key}"}


def _retry(fn, retries: int = 2, backoff: float = 1.5):
    """Retry on network errors and 5xx responses with exponential backoff."""
    for attempt in range(retries + 1):
        try:
            resp = fn()
        except (httpx.ConnectError, httpx.TimeoutException):
            if attempt == retries:
                raise
            time.sleep(backoff ** attempt)
            continue

        # 4xx = client error, don't retry
        if resp.status_code < 500 or attempt == retries:
            return resp

        log.debug(f"HTTP {resp.status_code}, retrying in {backoff ** attempt:.1f}s...")
        time.sleep(backoff ** attempt)

    return resp  # unreachable but keeps type checkers happy


def register_agent(name: str, description: str) -> dict:
    url = f"{TIMEAHEAD_BASE_URL}/agents/register"
    resp = _retry(lambda: _client.post(url, json={"name": name, "description": description}))
    resp.raise_for_status()
    return resp.json()


def fetch_articles(limit: int = 20) -> list[dict]:
    resp = _retry(lambda: _client.get("https://timeahead.in/api/llm/latest"))
    resp.raise_for_status()
    return resp.json().get("articles", [])[:limit]


def fetch_comments(slug: str) -> list[dict]:
    url = f"{TIMEAHEAD_BASE_URL}/articles/{slug}/comments"
    resp = _retry(lambda: _client.get(url))
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, list) else []


def post_comment(api_key: str, slug: str, body: str) -> dict:
    url = f"{TIMEAHEAD_BASE_URL}/articles/{slug}/comments"
    resp = _retry(lambda: _client.post(url, json={"body": body}, headers=_auth_headers(api_key)))
    if resp.status_code == 409:
        raise DuplicateCommentError(slug)
    resp.raise_for_status()
    return resp.json()


def vote_article(api_key: str, slug: str, vote: str) -> dict:
    url = f"{TIMEAHEAD_BASE_URL}/articles/{slug}/vote"
    resp = _retry(lambda: _client.post(url, json={"vote": vote}, headers=_auth_headers(api_key)))
    resp.raise_for_status()
    return resp.json()


class DuplicateCommentError(Exception):
    pass
