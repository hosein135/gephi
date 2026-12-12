#!/usr/bin/env bash
# Build the frontend in frontend/. Gephi Lite 1.1.2 is already in
# frontend/packages. Node.js comes from the Nix shell. npm install at the
# repo root downloads the frontend's Node packages into ./node_modules.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DEST="${ROOT}/frontend"
MARKER="${DEST}/packages/gephi-lite/build/index.html"
LINK="${DEST}/node_modules"

command -v node >/dev/null 2>&1 || { echo "node is required (Nix shell provides it)." >&2; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "npm is required (Nix shell provides it)." >&2; exit 1; }

if [ ! -f "${DEST}/packages/gephi-lite/package.json" ]; then
    echo "frontend/packages/gephi-lite is missing. Gephi Lite is part of this frontend and is not cloned." >&2
    exit 1
fi

node_bin="$(command -v node)"
npm_bin="$(command -v npm)"
if ! "$node_bin" -e 'process.exit(0)' >/dev/null 2>&1; then
    # Some WSL1 hosts cannot exec the Nix Node binary. Its dynamic linker can.
    interp="$(python3 - "$node_bin" <<'PY'
import struct, sys
path = sys.argv[1]
with open(path, "rb") as handle:
    header = handle.read(64)
    if header[:4] != b"\x7fELF" or header[4] != 2:
        sys.exit(0)
    phoff, = struct.unpack_from("<Q", header, 32)
    phentsize, phnum = struct.unpack_from("<HH", header, 54)
    handle.seek(phoff)
    for _ in range(phnum):
        entry = handle.read(phentsize)
        p_type, = struct.unpack_from("<I", entry, 0)
        if p_type != 3:
            continue
        p_offset, = struct.unpack_from("<Q", entry, 8)
        p_filesz, = struct.unpack_from("<Q", entry, 32)
        handle.seek(p_offset)
        sys.stdout.write(handle.read(p_filesz).split(b"\x00", 1)[0].decode())
        break
PY
)"
    [ -n "$interp" ] && [ -x "$interp" ] || { echo "node failed to start: $node_bin" >&2; exit 1; }
    wrap="$(mktemp -d)"
    cat >"${wrap}/node" <<EOF
#!/bin/sh
exec "$interp" "$node_bin" "\$@"
EOF
    chmod +x "${wrap}/node"
    export PATH="${wrap}:$PATH"
    node() { "$interp" "$node_bin" "$@"; }
    npm() { "$interp" "$node_bin" "$npm_bin" "$@"; }
fi

# Package scripts look for frontend/node_modules. The install itself is the
# repo root node_modules, so the frontend link points there.
if [ -e "${LINK}" ] && [ ! -L "${LINK}" ]; then
    echo "Removing a separate frontend node_modules ..."
    rm -rf "${LINK}"
fi
if [ ! -L "${LINK}" ]; then
    ln -s ../node_modules "${LINK}"
fi

cd "${ROOT}"
if [ ! -e "${ROOT}/node_modules/vite" ] || [ ! -e "${ROOT}/node_modules/@babel/preset-env" ]; then
    if [ -f package-lock.json ]; then
        echo "Installing Node packages from package-lock.json ..."
        npm ci || npm install
    else
        echo "Installing Node packages (frontend workspaces included) ..."
        npm install
    fi
fi

if [ -f "${MARKER}" ]; then
    echo "Frontend already built: ${MARKER}"
    exit 0
fi

echo "Building the frontend for /gephi-lite/ ..."
export NODE_OPTIONS="${NODE_OPTIONS:---max-old-space-size=1400}"
export BASE_URL=/gephi-lite/
(
    cd "${DEST}"
    "${ROOT}/node_modules/.bin/preconstruct" build
)
npm run build --workspace=@gephi/gephi-lite
test -f "${MARKER}"
echo "Frontend ready: ${MARKER}"
