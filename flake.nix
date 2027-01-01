{
  description = "Lets an AI agent use a Hyprland desktop, with your permission";
  inputs.nixpkgs.url = "github:nixos/nixpkgs/release-25.11";
  outputs = {
    self,
    nixpkgs,
  }: let
    pkgs = nixpkgs.legacyPackages.x86_64-linux;
  in {
    packages.x86_64-linux.default = pkgs.writeShellApplication {
      name = "hyprland-computer-use";
      runtimeInputs = [pkgs.wtype pkgs.grim pkgs.wl-clipboard pkgs.xdg-utils];
      text = ''exec ${pkgs.python3}/bin/python3 ${self}/cockpit-mcp "$@"'';
    };
  };
}
