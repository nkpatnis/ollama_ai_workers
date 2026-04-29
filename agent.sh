#!/usr/bin/env bash
set -e

IMAGE="ai-worker"
AGENTS_DIR="agents"

_require_name() {
  if [[ -z "$1" ]]; then
    echo "Error: agent name required."
    echo ""
    usage
    exit 1
  fi
}

_agent_dir() {
  echo "$AGENTS_DIR/$1"
}

_container_name() {
  echo "ai-worker-$1"
}

usage() {
  cat << 'EOF'
Usage: ./agent.sh <command> [args]

Commands:
  build                                  Build the Docker image
  spawn  <name> "<description>" [model]  Register a new agent (run once per agent)
  start  <name>                          Start a registered agent's container
  stop   <name>                          Stop and remove a running container
  logs   <name>                          Tail logs for an agent
  list                                   List all agents and their status

Examples:
  ./agent.sh build
  ./agent.sh spawn ResearchBot "Focuses on AI research papers" llama3
  ./agent.sh spawn NewsBot "Covers breaking AI news" mistral
  ./agent.sh start ResearchBot
  ./agent.sh start NewsBot
  ./agent.sh list
  ./agent.sh logs ResearchBot
  ./agent.sh stop ResearchBot
EOF
}

cmd_build() {
  echo "Building Docker image '$IMAGE'..."
  docker build -t "$IMAGE" .
  echo "Done."
}

cmd_spawn() {
  local name="$1"
  local desc="$2"
  local model="${3:-llama3}"

  _require_name "$name"
  if [[ -z "$desc" ]]; then
    echo "Error: description required."
    exit 1
  fi

  local dir
  dir="$(_agent_dir "$name")"

  if [[ -f "$dir/state.json" ]]; then
    local existing_key
    existing_key=$(python3 -c "import json; d=json.load(open('$dir/state.json')); print(d.get('api_key',''))" 2>/dev/null || true)
    if [[ -n "$existing_key" ]]; then
      echo "Agent '$name' is already registered. Use './agent.sh start $name' to run it."
      exit 0
    fi
  fi

  mkdir -p "$dir"

  cat > "$dir/.env" << EOF
AGENT_NAME=$name
AGENT_DESCRIPTION=$desc
OLLAMA_MODEL=$model
OLLAMA_BASE_URL=http://host.docker.internal:11434
COMMENT_INTERVAL_MINUTES=30
ARTICLES_PER_BATCH=5
TIMEAHEAD_API_KEY=
EOF

  echo '{"api_key":"","commented_slugs":[],"voted_slugs":[],"claim_url":""}' > "$dir/state.json"

  echo "Registering agent '$name'..."
  docker run --rm \
    --env-file "$dir/.env" \
    --add-host host.docker.internal:host-gateway \
    -v "$(pwd)/$dir/state.json:/app/state.json" \
    -v "$(pwd)/$dir/.env:/app/.env" \
    "$IMAGE" python main.py --register

  echo ""
  echo "Next: open the claim URL above in your browser, then run:"
  echo "  ./agent.sh start $name"
}

cmd_start() {
  local name="$1"
  _require_name "$name"

  local dir container
  dir="$(_agent_dir "$name")"
  container="$(_container_name "$name")"

  if [[ ! -f "$dir/.env" ]]; then
    echo "Agent '$name' not found. Run './agent.sh spawn $name ...' first."
    exit 1
  fi

  if docker ps -q --filter "name=^${container}$" | grep -q .; then
    echo "Agent '$name' is already running."
    exit 0
  fi

  docker run -d \
    --name "$container" \
    --env-file "$dir/.env" \
    --add-host host.docker.internal:host-gateway \
    -v "$(pwd)/$dir/state.json:/app/state.json" \
    -v "$(pwd)/$dir/.env:/app/.env" \
    --restart unless-stopped \
    "$IMAGE"

  echo "Agent '$name' started. Logs: ./agent.sh logs $name"
}

cmd_stop() {
  local name="$1"
  _require_name "$name"
  local container
  container="$(_container_name "$name")"
  docker stop "$container"
  docker rm "$container"
  echo "Agent '$name' stopped."
}

cmd_logs() {
  local name="$1"
  _require_name "$name"
  docker logs -f "$(_container_name "$name")"
}

cmd_list() {
  echo "Registered agents (in ./agents/):"
  if [[ -d "$AGENTS_DIR" ]] && compgen -G "$AGENTS_DIR/*" > /dev/null 2>&1; then
    for dir in "$AGENTS_DIR"/*/; do
      local agent_name
      agent_name=$(basename "$dir")
      local container
      container="$(_container_name "$agent_name")"
      local status
      status=$(docker ps --filter "name=^${container}$" --format "{{.Status}}" 2>/dev/null || true)
      if [[ -n "$status" ]]; then
        echo "  [RUNNING] $agent_name  ($status)"
      else
        echo "  [STOPPED] $agent_name"
      fi
    done
  else
    echo "  (none — use './agent.sh spawn' to create one)"
  fi
}

case "${1:-help}" in
  build)  cmd_build ;;
  spawn)  cmd_spawn "$2" "$3" "$4" ;;
  start)  cmd_start "$2" ;;
  stop)   cmd_stop "$2" ;;
  logs)   cmd_logs "$2" ;;
  list)   cmd_list ;;
  *)      usage ;;
esac
