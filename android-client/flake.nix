# Crowd Lunch Android client — build environment only.
#
# This devShell provides the tools needed to compile the app: a JDK, Gradle, and
# a pinned Android SDK. It deliberately does NOT include the Android emulator or
# Android Studio — add them yourself if you need a virtual device or the IDE.
{
  description = "Crowd Lunch Android client — a Jetpack Compose Android app (com.crowdlunch.client)";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    android-nixpkgs = {
      url = "github:tadfisher/android-nixpkgs/stable";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    {
      self,
      nixpkgs,
      android-nixpkgs,
    }:
    let
      # android-nixpkgs only builds these platforms; keep the list in step
      # with whatever it publishes or evaluation fails on the missing ones.
      systems = [
        "x86_64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];
      forAllSystems = nixpkgs.lib.genAttrs systems;

      androidSdkFor =
        system:
        android-nixpkgs.sdk.${system} (
          sdkPkgs:
          with sdkPkgs;
          [
            cmdline-tools-latest
            platform-tools
            platforms-android-37-0
            build-tools-37-0-0
          ]
        );
    in
    {
      packages = forAllSystems (system: {
        android-sdk = androidSdkFor system;
        default = self.packages.${system}.android-sdk;
      });

      checks = forAllSystems (system: {
        # Forces evaluation of the devShell and of the SDK composition, catching
        # typos in android-nixpkgs attribute names (e.g. `platforms-android-37`
        # where the real name is `platforms-android-37-0`). Derivation *paths*
        # only, so nothing heavy is built.
        flake-eval = nixpkgs.legacyPackages.${system}.runCommand "check-flake-eval" {
          devShellDrv = self.devShells.${system}.default.drvPath;
          androidSdkDrv = self.packages.${system}.android-sdk.drvPath;
        } ''
          echo "devShell:   $devShellDrv"
          echo "androidSdk: $androidSdkDrv"
          touch $out
        '';
      });

      devShells = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          androidSdk = self.packages.${system}.android-sdk;
          sdkRoot = "${androidSdk}/share/android-sdk";
        in
        {
          default = pkgs.mkShell {
            packages = [
              pkgs.jdk21
              pkgs.gradle_9
              # Diagnostic and file-serving tools, so a one-command diagnostic
              # does not have to pull them ad hoc from nixpkgs each time.
              pkgs.openssl
              pkgs.python3
              androidSdk
            ];

            JAVA_HOME = pkgs.jdk21.home;
            ANDROID_HOME = sdkRoot;
            # Deprecated upstream but still read by some tooling.
            ANDROID_SDK_ROOT = sdkRoot;

            # AGP normally downloads a prebuilt `aapt2` linked against an FHS
            # loader, which cannot execute on NixOS. Point it at the copy that
            # ships inside the SDK instead.
            GRADLE_OPTS = "-Dorg.gradle.project.android.aapt2FromMavenOverride=${sdkRoot}/build-tools/37.0.0/aapt2";

            shellHook = ''
              echo "Crowd Lunch Android dev shell"
              echo "  JAVA_HOME    = $JAVA_HOME"
              echo "  ANDROID_HOME = $ANDROID_HOME"
              echo "  Build with:  ./gradlew assembleDebug"
            '';
          };
        }
      );
    };
}
