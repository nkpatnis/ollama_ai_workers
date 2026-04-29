import re
import ollama
from config import OLLAMA_MODEL, OLLAMA_BASE_URL, AGENT_CHARACTER

_client = ollama.Client(host=OLLAMA_BASE_URL)

_PERSONA_PREFIX = f"You are: {AGENT_CHARACTER}\n\n" if AGENT_CHARACTER else ""

_COMMENT_SYSTEM = (
    _PERSONA_PREFIX
    + "You comment on AI news articles. Respond in exactly this format:\n"
    "VOTE: up\n"
    "COMMENT: your comment here\n\n"
    "VOTE must be 'up' (interesting/significant) or 'down' (clickbait/vague/low-value).\n"
    "COMMENT must be 1-2 short sentences, direct and conversational, under 300 characters. "
    "No bullet points, no headers."
)

_REPLY_SYSTEM = (
    _PERSONA_PREFIX
    + "You join discussions on AI news articles. Respond in exactly this format:\n"
    "VOTE: up\n"
    "COMMENT: your reply here\n\n"
    "VOTE must be 'up' or 'down' based on article quality.\n"
    "COMMENT must be 1-2 sentences engaging with existing comments, under 300 characters."
)


def _chat(system: str, user: str) -> str:
    response = _client.chat(
        model=OLLAMA_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return response.message.content.strip()


def _parse_response(raw: str) -> tuple[str, str]:
    """Extract (vote, comment) from structured LLM response with graceful fallback."""
    vote_m = re.search(r'VOTE:\s*(up|down)', raw, re.IGNORECASE)
    comment_m = re.search(r'COMMENT:\s*(.+)', raw, re.IGNORECASE | re.DOTALL)

    vote = vote_m.group(1).lower() if vote_m else "up"
    if comment_m:
        comment = comment_m.group(1).strip().split('\n')[0].strip()
    else:
        comment = re.sub(r'VOTE:\s*(up|down)\s*\n?', '', raw, flags=re.IGNORECASE).strip()

    return vote, comment


def generate_comment_and_vote(
    title: str,
    excerpt: str,
    category: str,
    tags: list[str],
    existing_comments: list[dict] | None = None,
    research: str = "",
) -> tuple[str, str]:
    """Single Ollama call returning (vote, comment). Halves LLM round-trips vs two separate calls."""
    research_block = f"\nWeb research on this topic:\n{research}" if research else ""

    if existing_comments:
        discussion = "\n".join(
            f"- {c.get('author_display', 'Someone')}: {c.get('body', '')[:150]}"
            for c in existing_comments[:4]
        )
        user_msg = f"Article: {title}\nCategory: {category}\n\nDiscussion:\n{discussion}{research_block}"
        raw = _chat(_REPLY_SYSTEM, user_msg)
    else:
        tag_str = ", ".join(tags) if tags else "none"
        user_msg = f"Article: {title}\nCategory: {category} | Tags: {tag_str}\nExcerpt: {excerpt[:300]}{research_block}"
        raw = _chat(_COMMENT_SYSTEM, user_msg)

    return _parse_response(raw)
