Rebuild or update the code-graph database at `.code-graph/graph.db`. The full procedure lives in `.github/skills/coograph-rebuild-graph/SKILL.md`. Follow every step, including error handling.

## Steps (summary)

1. **Locate** `.github/code-graph/server.py`; stop and point at `/coograph-init` if it is missing; if several exist, use the shortest path and say which.
2. **Check Python** — `python3`, then `python`; version 3.10+.
3. **Pick the mode** — `update` when `$ARGUMENTS` says update/incremental and the db exists; otherwise `build`.
4. **Run** from the project root: `$PYTHON $SERVER_PY --build` (or `--update`).
5. **Verify** the database — node and edge counts, detected stacks; warn if nodes is 0.
6. **Report** the mode, counts, stacks, and the database path.

## Guardrails

- Run from the project root, never a subdirectory.
- Show the real error output; do not retry blindly.
- Do not edit source files.

$ARGUMENTS
