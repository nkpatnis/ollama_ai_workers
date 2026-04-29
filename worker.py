import time
import logging
import concurrent.futures
from config import COMMENT_INTERVAL_MINUTES, ARTICLES_PER_BATCH
import state as st
import timeahead_client as ta
import ollama_client as llm
import web_search
from timeahead_client import DuplicateCommentError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

_COMMENT_FETCH_WORKERS = 5  # concurrent HTTP workers for pre-fetching discussion threads


def _fetch_comments_safe(slug: str) -> list[dict]:
    try:
        return ta.fetch_comments(slug)
    except Exception:
        return []


def _process_article(api_key: str, article: dict, existing_comments: list[dict], state: dict) -> bool:
    slug = article["slug"]
    title = article.get("title", "")
    excerpt = article.get("excerpt", "") or ""
    category = article.get("category", "")
    tags = article.get("tags_list", []) or []

    if slug in state["commented_slugs"]:
        return False

    already_voted = slug in state.get("voted_slugs", [])

    if existing_comments:
        log.info(f"Joining discussion ({len(existing_comments)} comments) on: {title[:55]}")
    else:
        log.info(f"First comment on: {title[:60]}")

    research = web_search.search_topic(title)
    if research:
        log.info(f"Web research fetched for '{title[:50]}'")

    try:
        vote, comment = llm.generate_comment_and_vote(
            title, excerpt, category, tags,
            existing_comments if existing_comments else None,
            research=research,
        )
    except Exception as e:
        log.error(f"Ollama error for '{slug}': {e}")
        return False

    if not already_voted:
        try:
            ta.vote_article(api_key, slug, vote)
            log.info(f"Voted '{vote}' on '{slug}'")
            state.setdefault("voted_slugs", [])
            if slug not in state["voted_slugs"]:
                state["voted_slugs"].append(slug)
            st.save(state)
        except Exception as e:
            log.debug(f"Vote failed for '{slug}': {e}")

    if len(comment) > 2000:
        comment = comment[:1997] + "..."

    try:
        result = ta.post_comment(api_key, slug, comment)
        log.info(f"Comment posted (id={result.get('id')}) on '{slug}'")
        st.add_commented_slug(state, slug)
        return True
    except DuplicateCommentError:
        log.info(f"Already commented on '{slug}' (409), skipping.")
        st.add_commented_slug(state, slug)
        return False
    except Exception as e:
        log.error(f"Failed to post comment on '{slug}': {e}")
        return False


def run_once(state: dict) -> int:
    api_key = state.get("api_key", "")
    if not api_key:
        log.error("No API key in state. Run registration first.")
        return 0

    try:
        articles = ta.fetch_articles(limit=ARTICLES_PER_BATCH * 3)
    except Exception as e:
        log.error(f"Failed to fetch articles: {e}")
        return 0

    unseen = [
        a for a in articles
        if a.get("slug") and a["slug"] not in state["commented_slugs"]
    ][:ARTICLES_PER_BATCH]

    if not unseen:
        log.info("No new articles to comment on.")
        return 0

    # pre-fetch existing discussion threads for all articles concurrently
    slugs = [a["slug"] for a in unseen]
    workers = min(len(slugs), _COMMENT_FETCH_WORKERS)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        comments_list = list(pool.map(_fetch_comments_safe, slugs))
    comment_map = dict(zip(slugs, comments_list))

    return sum(
        _process_article(api_key, a, comment_map.get(a["slug"], []), state)
        for a in unseen
    )


def run_loop(state: dict) -> None:
    interval_seconds = COMMENT_INTERVAL_MINUTES * 60
    log.info(f"Worker started — commenting every {COMMENT_INTERVAL_MINUTES} minutes.")
    while True:
        count = run_once(state)
        log.info(f"Batch done. Comments posted: {count}. Next run in {COMMENT_INTERVAL_MINUTES}m.")
        time.sleep(interval_seconds)
