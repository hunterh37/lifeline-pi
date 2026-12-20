# EchoStep: rules for Claude

## NO BRANCHES (HARD, user 2026-12-20)
Work, commit and push directly on `main`. Never create a feature branch or a worktree branch.
Before committing, run `git pull --rebase origin main`. Resolve any conflicts yourself without stopping to ask,
then build or test the affected part (relay `pytest`, `pio run` in `esp32/`) before pushing.
