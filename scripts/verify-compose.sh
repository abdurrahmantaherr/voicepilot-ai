#!/usr/bin/env bash
# Phase 2.2 acceptance checks for the local Docker Compose stack.
#
# Usage (from anywhere, with the stack running):
#   scripts/verify-compose.sh
#
# Prints PASS/FAIL per check and exits non-zero if anything failed.
# Secrets are read from .env but never printed.

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

failures=0
pass() { printf '  \033[32mPASS\033[0m  %s\n' "$1"; }
fail() { printf '  \033[31mFAIL\033[0m  %s\n' "$1"; failures=$((failures + 1)); }
check() { # check "description" command...
  local desc=$1; shift
  if "$@" >/dev/null 2>&1; then pass "$desc"; else fail "$desc"; fi
}
http_code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }

SERVICES=(postgres redis qdrant livekit prometheus grafana)

echo "== Configuration"
if [[ ! -f .env ]]; then
  fail ".env exists (copy .env.example to .env and fill it in)"
  exit 1
fi
pass ".env exists"
set -a
# shellcheck disable=SC1091
source .env
set +a
if grep -Eq '=change-me$' .env; then fail ".env has no 'change-me' placeholders left"; else pass ".env has no 'change-me' placeholders left"; fi
if (( ${#VP_LIVEKIT_API_SECRET} >= 32 )); then pass "LiveKit secret is at least 32 characters"; else fail "LiveKit secret is at least 32 characters"; fi
check "docker compose config is valid" docker compose config --quiet

echo "== Health (waiting up to 180s for all services)"
all_healthy=false
for _ in $(seq 1 60); do
  unhealthy=$(docker compose ps --all --format '{{.Service}} {{.Health}}' | awk '$2 != "healthy"')
  running=$(docker compose ps --format '{{.Service}}' | wc -l)
  if [[ -z "$unhealthy" && "$running" -eq ${#SERVICES[@]} ]]; then all_healthy=true; break; fi
  sleep 3
done
for svc in "${SERVICES[@]}"; do
  state=$(docker compose ps --all --format '{{.Service}} {{.Health}}' | awk -v s="$svc" '$1 == s {print $2}')
  if [[ "$state" == "healthy" ]]; then pass "$svc is healthy"; else fail "$svc is healthy (state: ${state:-not running})"; fi
done
$all_healthy || echo "  (not all services became healthy; later checks may fail)"

echo "== Network exposure"
published=$(docker compose ps --format '{{.Ports}}' | tr ',' '\n' | grep -- '->' | sed 's/^ *//')
not_local=$(echo "$published" | grep -v '^127\.0\.0\.1:' || true)
if [[ -n "$published" && -z "$not_local" ]]; then
  pass "all published ports bind to 127.0.0.1 only ($(echo "$published" | wc -l) mappings)"
else
  fail "all published ports bind to 127.0.0.1 only; offending: ${not_local:-none published}"
fi

echo "== Least privilege"
for svc in "${SERVICES[@]}"; do
  cid=$(docker compose ps -q "$svc")
  if [[ -z "$cid" ]]; then fail "$svc runs as non-root (container missing)"; continue; fi
  # UIDs of the service's real processes (docker top requires the pid column to be included).
  uids=$(docker top "$cid" -eo pid,uid 2>/dev/null | awk 'NR > 1 {print $2}' | sort -u | tr '\n' ' ')
  if [[ -n "$uids" && ! " $uids " =~ " 0 " ]]; then pass "$svc runs as non-root (uid ${uids% })"; else fail "$svc runs as non-root (uids: ${uids:-unknown})"; fi
  nnp=$(docker inspect "$cid" --format '{{json .HostConfig.SecurityOpt}}')
  if [[ "$nnp" == *no-new-privileges:true* ]]; then pass "$svc has no-new-privileges"; else fail "$svc has no-new-privileges"; fi
done

echo "== Service checks"
pg_version=$(docker compose exec -T postgres psql -U "$VP_POSTGRES_USER" -d "$VP_POSTGRES_DB" -tAc 'SHOW server_version' 2>/dev/null | tr -d '[:space:]')
if [[ "$pg_version" == 18.* ]]; then pass "PostgreSQL answers queries (version $pg_version)"; else fail "PostgreSQL answers queries (got '${pg_version}')"; fi

noauth=$(docker compose exec -T redis env -u REDISCLI_AUTH redis-cli ping 2>&1)
if [[ "$noauth" == *NOAUTH* ]]; then pass "Redis rejects clients without the password"; else fail "Redis rejects clients without the password"; fi
check "Redis accepts the .env password" bash -c '[[ "$(docker compose exec -T redis redis-cli ping)" == *PONG* ]]'

if [[ "$(http_code http://127.0.0.1:6333/collections)" == "401" ]]; then pass "Qdrant rejects requests without the API key"; else fail "Qdrant rejects requests without the API key"; fi
if [[ "$(http_code -H "api-key: $VP_QDRANT_API_KEY" http://127.0.0.1:6333/collections)" == "200" ]]; then pass "Qdrant accepts the .env API key"; else fail "Qdrant accepts the .env API key"; fi

if [[ "$(http_code http://127.0.0.1:7880/)" == "200" ]]; then pass "LiveKit answers on 127.0.0.1:7880"; else fail "LiveKit answers on 127.0.0.1:7880"; fi

targets_ok=false
for _ in $(seq 1 20); do
  if curl -fsS http://127.0.0.1:9090/api/v1/targets | python3 -c '
import json, sys
t = json.load(sys.stdin)["data"]["activeTargets"]
sys.exit(0 if t and all(x["health"] == "up" for x in t) else 1)'; then targets_ok=true; break; fi
  sleep 3
done
if $targets_ok; then pass "all Prometheus scrape targets are up (prometheus, livekit)"; else fail "all Prometheus scrape targets are up"; fi

if [[ "$(http_code -u admin:admin http://127.0.0.1:3001/api/user)" == "401" ]]; then pass "Grafana rejects default admin/admin"; else fail "Grafana rejects default admin/admin"; fi
if [[ "$(http_code -u "$VP_GRAFANA_ADMIN_USER:$VP_GRAFANA_ADMIN_PASSWORD" http://127.0.0.1:3001/api/user)" == "200" ]]; then pass "Grafana accepts the .env admin login"; else fail "Grafana accepts the .env admin login"; fi
ds=$(curl -s -u "$VP_GRAFANA_ADMIN_USER:$VP_GRAFANA_ADMIN_PASSWORD" http://127.0.0.1:3001/api/datasources/uid/prometheus/health)
if [[ "$ds" == *'"status":"OK"'* ]]; then pass "Grafana's Prometheus data source works"; else fail "Grafana's Prometheus data source works"; fi

echo
if (( failures == 0 )); then
  echo "All checks passed."
else
  echo "$failures check(s) failed."
  exit 1
fi
