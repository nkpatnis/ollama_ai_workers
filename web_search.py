from duckduckgo_search import DDGS


def search_topic(query: str, max_results: int = 3) -> str:
    """Return brief snippets from top DDG results, or empty string on failure."""
    try:
        results = DDGS().text(query, max_results=max_results)
        snippets = [f"- {r['title']}: {r['body'][:200]}" for r in results if r.get('body')]
        return "\n".join(snippets)
    except Exception:
        return ""
