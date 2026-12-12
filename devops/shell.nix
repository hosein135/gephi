# Dev shell. Gephi is pkgs.gephi. Python is the Nix interpreter, not the OS one.
{
  pkgs,
}:
let
  pythonBin = "${pkgs.python3}/bin/python3";

  resolveRoot = ''
    resolve_gephi_ic_root() {
      if [ -n "''${GEPHI_IC_ROOT:-}" ] && [ -f "''${GEPHI_IC_ROOT}/backend/server.py" ]; then
        printf '%s\n' "''${GEPHI_IC_ROOT}"
        return 0
      fi
      local dir="''${PWD}"
      while [ -n "$dir" ] && [ "$dir" != "/" ]; do
        if [ -f "$dir/backend/server.py" ] && [ -d "$dir/database/iscas85" ]; then
          printf '%s\n' "$dir"
          return 0
        fi
        dir="$(dirname "$dir")"
      done
      echo "gephi-ic: could not find backend/server.py" >&2
      echo "Set GEPHI_IC_ROOT to the repo root or run from the project tree." >&2
      return 1
    }
  '';

  exportAppEnv = ''
    ${resolveRoot}
    if ! GEPHI_IC_ROOT="$(resolve_gephi_ic_root)"; then
      exit 1
    fi
    export GEPHI_IC_ROOT
    export PYTHONNOUSERSITE=1
    export PYTHONDONTWRITEBYTECODE=1
    export PYTHONUNBUFFERED=1
    export PYTHONPATH="''${GEPHI_IC_ROOT}/backend''${PYTHONPATH:+:''${PYTHONPATH}}"
    export GEPHI_IC_PYTHON="${pythonBin}"
    export GEPHI_IC_DB="''${GEPHI_IC_DB:-''${GEPHI_IC_ROOT}/database/iscas85.sqlite}"
    export GEPHI_IC_GEXF="''${GEPHI_IC_GEXF:-''${GEPHI_IC_ROOT}/database/gexf}"
    export GEPHI_IC_HOST="''${GEPHI_IC_HOST:-127.0.0.1}"
    export GEPHI_IC_PORT="''${GEPHI_IC_PORT:-3020}"
    export SSL_CERT_FILE="${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"
    export PATH="${pkgs.python3}/bin:${pkgs.gephi}/bin:${pkgs.curl}/bin:$PATH"
  '';

  load = pkgs.writeShellScriptBin "gephi-ic-load" ''
    set -euo pipefail
    ${exportAppEnv}
    exec "${pythonBin}" "''${GEPHI_IC_ROOT}/backend/iscas.py"
  '';

  serve = pkgs.writeShellScriptBin "gephi-ic-serve" ''
    set -euo pipefail
    ${exportAppEnv}
    exec "${pythonBin}" "''${GEPHI_IC_ROOT}/backend/server.py"
  '';

  shell = pkgs.mkShell {
    packages = [
      pkgs.python3
      pkgs.gephi
      load
      serve
      pkgs.cacert
      pkgs.curl
      pkgs.git
      pkgs.coreutils
      pkgs.gawk
      pkgs.gnused
      pkgs.which
      pkgs.procps
    ];

    shellHook = ''
      ${exportAppEnv}
      echo "ISCAS'85 Gephi shell"
      echo "  Python: ${pythonBin}"
      echo "  Gephi: ${pkgs.gephi}/bin/gephi"
      echo "  Repo root: $GEPHI_IC_ROOT"
      echo "  Database: $GEPHI_IC_DB"
      echo "  gephi-ic-load — build the SQLite database and GEXF files"
      echo "  gephi-ic-serve — circuit page on :3020"
      echo "  gephi database/gexf/c17.gexf — open a netlist in Gephi"
    '';
  };
in
{
  inherit
    load
    serve
    shell
    ;
}
