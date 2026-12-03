# Coding standards

What a reviewer enforces, on the grounds that no guardrail can. Everything mechanical
already has a home: `scripts/check.sh`, the pre-commit hooks in
`.pre-commit-config.yaml`, and the two workflows in `.github/workflows/`. Read those
rather than restating them here.

## Commit messages

One sentence, imperative, sentence case, no prefix:

```text
Let racers change lanes and add Walls nobody can jump
```

Not `feat: lane switching`. The subject has to stand alone, because history is read
with `git log --oneline`. The body carries the *why* — the constraint that shaped the
change, the alternative that was rejected — and not a restatement of the diff.

## A behaviour change fixes the docs it falsifies, in the same commit

`GLOSSARY.md` defines the domain, and each component's `AGENTS.md` describes how that
component behaves. Tuning a constant, renaming a concept, or adding a rule makes a
sentence somewhere false, and the commit that makes it false corrects it.

The failure mode to watch for is prose asserting physics the code does not have:
`GLOSSARY.md` once claimed a Jump "pays a small forward boost while airborne" while
`JUMP_BOOST` was `0.0` and documented as deliberately disabled, and the docs claimed a
Track is as wide as the pack while the code sized it to the player count. Compare the
sentence to `game/config.py` before trusting it.

## Numbers in prose are claims

A height, a rate or a duration written into a doc is a claim about code someone else
can change. Where a number matters to a rule — the jump apex sitting between a Crate
and a Wall — pin it with a test next to the rule, so prose that drifts shows up as a
red build rather than as a wrong idea.
