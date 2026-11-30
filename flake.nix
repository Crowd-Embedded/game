{
  description = "Crowd Lunch 2D game: backend, spectator display, player client";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];
      forAllSystems =
        f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = with pkgs; [
            python313
            nodejs_22
            ruff
          ];
          shellHook = ''
            echo "python3, node and ruff are on PATH."
            echo "First run in a checkout:"
            echo "  python3 -m venv backend/.venv"
            echo "  backend/.venv/bin/pip install -r requirements-dev.txt"
            echo "Then: ./scripts/check.sh"
          '';
        };
      });
    };
}
