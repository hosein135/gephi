#!/usr/bin/env bash
# Build Gephi Lite 1.1.2 from https://github.com/gephi/gephi-lite
# so the circuit page can embed it. The result is vendor/gephi-lite.
set -euo pipefail

TAG="@gephi/gephi-lite@1.1.2"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DEST="${ROOT}/vendor/gephi-lite"
MARKER="${DEST}/packages/gephi-lite/build/index.html"

if [ -f "${MARKER}" ]; then
    echo "Gephi Lite already built: ${MARKER}"
    exit 0
fi

command -v git >/dev/null 2>&1 || { echo "git is required to clone Gephi Lite." >&2; exit 1; }
command -v node >/dev/null 2>&1 || { echo "node is required to build Gephi Lite." >&2; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "npm is required to build Gephi Lite." >&2; exit 1; }

echo "Cloning ${TAG} ..."
rm -rf "${DEST}"
git clone --depth 1 --branch "${TAG}" https://github.com/gephi/gephi-lite.git "${DEST}"

echo "Installing Gephi Lite dependencies ..."
cd "${DEST}"
# npm ci rejects this tag's lockfile on npm 11 (graphology@0.25.4 is missing).
# The upstream instructions use npm install.
npm install

echo "Building Gephi Lite for /gephi-lite/ ..."
# Production sourcemaps exhaust the heap while Vite renders chunks.
node -e "const fs=require('fs'); const p='packages/gephi-lite/vite.config.mts'; const s=fs.readFileSync(p,'utf8'); if(!s.includes('sourcemap: false')) fs.writeFileSync(p, s.replace('sourcemap: true','sourcemap: false'));"
export NODE_OPTIONS="${NODE_OPTIONS:---max-old-space-size=1400}"
BASE_URL=/gephi-lite/ npm run build
test -f "${MARKER}"
echo "Gephi Lite ready: ${MARKER}"
