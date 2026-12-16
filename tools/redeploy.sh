#!/usr/bin/env bash
# Rebuild the local container from the working tree and restart it, so a
# change can be tried in the running app. This is the test loop after every
# change; it publishes nothing.
#
#   tools/redeploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

docker compose up -d --build
# Tiles is on the host's network and listens on HOST_PORT from .env.
port=$(sed -n 's/^HOST_PORT=//p' .env 2>/dev/null | tail -1)
port=${port:-5005}
# /api/health answers without a session, so it works before setup too.
for _ in $(seq 1 30); do
    code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/api/health" || true)
    if [ "$code" = 200 ]; then
        version=$(docker compose exec -T tiles python -c 'import app; print(app.APP_VERSION)' 2>/dev/null || echo "?")
        echo "Up: http://localhost:$port (version $version)"
        exit 0
    fi
    sleep 1
done
echo "The container did not come up. Logs:" >&2
docker compose logs --tail 40 >&2
exit 1
