#!/usr/bin/env bash
# ISCAS'85 netlists in SQLite, drawn in the browser and in Gephi (pkgs.gephi).
#
#   ./run.sh                 # build the database, page on :3020, Gephi if a display exists
#   ./run.sh --prep-only     # Nix env and the database only
#   ./run.sh --gephi c432    # open that circuit's GEXF in Gephi
#   ./run.sh --force-setup   # rebuild the cached Nix env
set -euo pipefail

RED='\033[0;31m'; YELLOW='\033[1;33m'; GREEN='\033[0;32m'; CYAN='\033[0;36m'; NC='\033[0m'
info()  { echo -e "${GREEN}[gephi-ic]${NC} $*"; }
warn()  { echo -e "${YELLOW}[gephi-ic]${NC} $*"; }
error() { echo -e "${RED}[gephi-ic]${NC} $*" >&2; }
step()  { echo -e "${CYAN}[gephi-ic]${NC} $*"; }

sanitize_shell_file() {
    local f="$1"
    [ -f "${f}" ] || return 0
    if ! grep -q $'\r' "${f}" 2>/dev/null; then
        return 0
    fi
    local tmp="${f}.lf.$$"
    tr -d '\r' < "${f}" > "${tmp}" && mv -f "${tmp}" "${f}"
}

sanitize_shell_file "${BASH_SOURCE[0]}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"
FLAKE_DIR="${SCRIPT_DIR}/devops"
NIX_PIN_VERSION="2.28.5"
NIX_INSTALL_URL="https://releases.nixos.org/nix/nix-${NIX_PIN_VERSION}/install"

FORCE_SETUP=false
PREP_ONLY=false
DO_LAUNCH=false
GEPHI_ONLY=""
SERVER_PID=""
GEPHI_PID=""
PORT="${PORT:-3020}"
CLEANING_UP=false
INTERRUPTED=false

while [ "$#" -gt 0 ]; do
    case "$1" in
        --help|-h)
            cat <<'EOF'
ISCAS'85 circuit explorer — Gephi from Nixpkgs plus a local netlist page.

  ./run.sh                 database, page on :3020, Gephi when a display exists
  ./run.sh --prep-only     Nix env and the SQLite / GEXF database
  ./run.sh --gephi c432    open that circuit in Gephi
  ./run.sh --force-setup   rebuild the cached Nix env

Packages come from devops/.tack (nixpkgs 25.05): pkgs.gephi and python3.
EOF
            exit 0 ;;
        --__launch)    DO_LAUNCH=true ;;
        --force-setup) FORCE_SETUP=true ;;
        --prep-only)   PREP_ONLY=true ;;
        --gephi)
            shift
            GEPHI_ONLY="${1:-c17}"
            ;;
        *)
            warn "Unknown argument: $1" ;;
    esac
    shift || true
done

source_nix_profile() {
    if [ -f /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh ]; then
        # shellcheck source=/dev/null
        . /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
    elif [ -f "${HOME}/.nix-profile/etc/profile.d/nix.sh" ]; then
        # shellcheck source=/dev/null
        . "${HOME}/.nix-profile/etc/profile.d/nix.sh"
    elif [ -f /etc/profile.d/nix.sh ]; then
        # shellcheck source=/dev/null
        . /etc/profile.d/nix.sh
    fi
}

enable_flakes() {
    export NIX_CONFIG="${NIX_CONFIG:-}
experimental-features = nix-command flakes
warn-dirty = false
"
}

ensure_nix() {
    source_nix_profile || true
    enable_flakes
    if command -v nix >/dev/null 2>&1; then
        info "Nix: $(nix --version 2>/dev/null | head -n 1)"
        return 0
    fi
    step "Nix not found — installing Nix ${NIX_PIN_VERSION} ..."
    command -v curl >/dev/null 2>&1 || { error "curl is required to install Nix."; return 1; }
    local installer="${TMPDIR:-/tmp}/nix-${NIX_PIN_VERSION}-install.sh"
    curl -fsSL "${NIX_INSTALL_URL}" -o "${installer}"
    sh "${installer}" --no-daemon --yes --no-channel-add
    rm -f "${installer}"
    source_nix_profile || true
    command -v nix >/dev/null 2>&1 || {
        error "Nix installed but not on PATH. Open a new terminal and run ./run.sh again."
        return 1
    }
}

enter_shell() {
    if [ "${DO_LAUNCH}" = true ]; then
        return 0
    fi
    ensure_nix
    local extra=()
    [ "${FORCE_SETUP}" = true ] && extra+=(--force-setup)
    [ "${PREP_ONLY}" = true ] && extra+=(--prep-only)
    if [ -n "${GEPHI_ONLY}" ]; then
        extra+=(--gephi "${GEPHI_ONLY}")
    fi
    step "Opening the Nix shell (pkgs.gephi, python3) ..."
    exec nix develop "${FLAKE_DIR}" --accept-flake-config --command \
        bash "${SCRIPT_DIR}/run.sh" --__launch "${extra[@]}"
}

stop_pid() {
    local pid="$1"
    [ -n "${pid}" ] && kill -0 "${pid}" 2>/dev/null || return 0
    kill -TERM "${pid}" 2>/dev/null || true
    sleep 0.3
    kill -KILL "${pid}" 2>/dev/null || true
}

shutdown_stack() {
    local code=$?
    if [ "${CLEANING_UP}" = true ]; then
        return 0
    fi
    CLEANING_UP=true
    trap - INT TERM EXIT
    stop_pid "${SERVER_PID}"
    stop_pid "${GEPHI_PID}"
    info "Stopped."
    if [ "${INTERRUPTED}" = true ]; then
        exit 0
    fi
    exit "${code}"
}

on_signal() {
    INTERRUPTED=true
    shutdown_stack
}

launch_gephi() {
    local name="$1"
    local gexf="${GEPHI_IC_GEXF:-${SCRIPT_DIR}/database/gexf}/${name}.gexf"
    if [ ! -f "${gexf}" ]; then
        error "Missing ${gexf}"
        return 1
    fi
    if ! command -v gephi >/dev/null 2>&1; then
        error "gephi is not on PATH. Run ./run.sh so the Nix shell provides pkgs.gephi."
        return 1
    fi
    if [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        warn "No graphical session. The graph is ready for Gephi:"
        warn "  gephi ${gexf}"
        return 0
    fi
    step "Opening ${name} in Gephi ..."
    gephi "${gexf}" >/dev/null 2>&1 &
    GEPHI_PID=$!
}

enter_shell

export GEPHI_IC_ROOT="${SCRIPT_DIR}"
export GEPHI_IC_PORT="${PORT}"
step "Building the ISCAS'85 SQLite database and GEXF files ..."
gephi-ic-load

if [ -n "${GEPHI_ONLY}" ]; then
    launch_gephi "${GEPHI_ONLY}"
    wait "${GEPHI_PID:-}" 2>/dev/null || true
    exit 0
fi

if [ "${PREP_ONLY}" = true ]; then
    info "Database: ${GEPHI_IC_DB}"
    info "GEXF:     ${GEPHI_IC_GEXF}"
    exit 0
fi

trap on_signal INT TERM
trap shutdown_stack EXIT

step "Page on http://127.0.0.1:${PORT}/"
gephi-ic-serve &
SERVER_PID=$!
sleep 0.4
launch_gephi "c17" || true
info "Circuits: http://127.0.0.1:${PORT}/"
info "Gephi file: ${GEPHI_IC_GEXF}/c17.gexf"
wait "${SERVER_PID}"
