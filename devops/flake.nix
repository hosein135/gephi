# ISCAS'85 circuit explorer. Gephi comes from pkgs.gephi (NixOS 25.05).
{
  description = "Gephi explorer for the ISCAS'85 integrated-circuit benchmarks";

  # Package versions are pinned in ./.tack (tack). This flake has no inputs of
  # its own, so `nix flake update` cannot move nixpkgs.
  outputs =
    { self, ... }@args:
    let
      inputs = (import ./.tack) {
        overrides = args.tackOverrides or { };
      };
      inherit (inputs) nixpkgs;
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];
      forAllSystems = nixpkgs.lib.genAttrs systems;
    in
    {
      devShells = forAllSystems (
        system:
        let
          pkgs = import nixpkgs { inherit system; };
          app = import ./shell.nix { inherit pkgs; };
        in
        {
          default = app.shell;
        }
      );

      packages = forAllSystems (
        system:
        let
          pkgs = import nixpkgs { inherit system; };
          app = import ./shell.nix { inherit pkgs; };
        in
        {
          inherit (app) load serve;
          default = app.serve;
          gephi = pkgs.gephi;
        }
      );
    };
}
