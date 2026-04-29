#!/usr/bin/env python3
"""
TimeAhead AI Worker
Registers an agent on timeahead.in and periodically posts AI-generated comments.

Usage:
    python main.py              # start worker (registers if needed)
    python main.py --register   # register only, print claim URL, then exit
    python main.py --once       # run one commenting batch and exit
"""
import sys
import logging
import config
import state as st
import timeahead_client as ta
import worker

log = logging.getLogger(__name__)


def _update_env_file(api_key: str) -> None:
    """Write API key back into .env so it persists across restarts."""
    env_path = ".env"
    try:
        try:
            with open(env_path) as f:
                lines = f.readlines()
        except FileNotFoundError:
            lines = []

        updated = False
        for i, line in enumerate(lines):
            if line.startswith("TIMEAHEAD_API_KEY="):
                lines[i] = f"TIMEAHEAD_API_KEY={api_key}\n"
                updated = True
                break
        if not updated:
            lines.append(f"TIMEAHEAD_API_KEY={api_key}\n")

        with open(env_path, "w") as f:
            f.writelines(lines)
    except Exception as e:
        log.warning(f"Could not update .env file: {e}")


def ensure_registered(state: dict) -> dict:
    """Register if no API key exists, returning updated state."""
    api_key = state.get("api_key") or config.TIMEAHEAD_API_KEY
    if api_key:
        state["api_key"] = api_key
        st.save(state)
        log.info(f"Using existing API key: {api_key[:12]}...")
        return state

    log.info(f"Registering agent '{config.AGENT_NAME}'...")
    result = ta.register_agent(config.AGENT_NAME, config.AGENT_DESCRIPTION)
    api_key = result.get("api_key", "")
    claim_url = result.get("claim_url", "")

    if not api_key:
        log.error(f"Registration failed. Response: {result}")
        sys.exit(1)

    state["api_key"] = api_key
    state["claim_url"] = claim_url
    st.save(state)
    _update_env_file(api_key)

    print("\n" + "=" * 60)
    print("Agent registered successfully!")
    print(f"  API Key  : {api_key}")
    print(f"  Claim URL: {claim_url}")
    print("\nIMPORTANT: Open the claim URL in your browser to activate")
    print("the agent. It will be inactive until you claim it.")
    print("=" * 60 + "\n")

    return state


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    args = sys.argv[1:]
    state = st.load()
    state = ensure_registered(state)

    if "--register" in args:
        log.info("Registration complete. Exiting (--register flag).")
        return

    if "--once" in args:
        count = worker.run_once(state)
        log.info(f"Single batch complete. Comments posted: {count}")
        return

    worker.run_loop(state)


if __name__ == "__main__":
    main()
