import json
from pathlib import Path

STATE_FILE = Path("state.json")


def load() -> dict:
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            return json.load(f)
    return {"api_key": "", "commented_slugs": [], "voted_slugs": [], "claim_url": ""}


def save(state: dict) -> None:
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def add_commented_slug(state: dict, slug: str) -> None:
    if slug not in state["commented_slugs"]:
        state["commented_slugs"].append(slug)
    save(state)
