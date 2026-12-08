# Continuous integration

Two workflows, both in `.github/workflows/`, both also linted by `actionlint` as the
first step of `check`.

## `check`

Runs `./scripts/check.sh` on every push and pull request, after installing
`requirements-dev.txt` and node 22. That script covers `backend/` and `frontend/`;
`android-client/` has its own Nix dev-shell gate.

## `android`

Runs `testDebugUnitTest` and builds the debug APK on every pull request, on every push
to `main`, and on demand. The Nix store is cached between runs, because the
android-nixpkgs SDK is the slowest thing to fetch.

- **Pull requests** publish the APK as an artifact *and* attach it to an `apk-pr-<number>`
  prerelease, then upsert a single comment carrying the download link. Artifact URLs
  need a GitHub login; a release asset does not, which is why the PR links the release.
- **Forks** build and upload the artifact, then skip the publish steps, where
  `GITHUB_TOKEN` is read-only.
- **Pushes to main** build only, with nothing to link to.

Cold dependency resolution occasionally cannot reach the Gradle plugin repositories
from a hosted runner — it produced a "plugin not found" failure on this workflow's first
run that the identical build passed on retry. The test/build step retries once.

## Reading a failed run

`gh run view <id> --log` prints thousands of lines of Nix and Gradle noise around the
twelve that matter. Start with `gh run view <id> --log-failed`, and use
`gh run view <id> --json jobs` for status alone.

`gh` is not on `PATH` here; it comes from `nix-shell -p gh`, as `docs/agents/issue-tracker.md`
records.
