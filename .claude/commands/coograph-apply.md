Implement tasks from an OpenSpec change below. Work through `tasks.md` in order, marking each task done. The full procedure lives in `.github/skills/coograph-apply/SKILL.md`. Follow it exactly.

## Steps (summary)

1. **Identify the change** — use the name from `$ARGUMENTS`, matching `openspec/changes/<name>/` or `<date>-<name>/`. With no argument, list `openspec/changes/` (excluding `archive/`), use the only active change, or ask.
2. **Read context** — `proposal.md`, every `specs/<capability>/spec.md`, and `tasks.md`. Report `N/M tasks complete — working on: <next task>`.
3. **Classify size** — quick (≤3 tasks, ≤50 lines, no new files) runs a lightweight logic check; standard runs full self-verification and the review gate.
4. **Implement in order** — announce the task, read every file in full before editing, validate every field and type name against the source before using it, make the edits, then flip `- [ ]` to `- [x]` immediately.
5. **Self-verify, then review** — feature inventory and spec-text match; then run `/coograph-review` for standard changes. Record findings under a "Review Fixes" heading in `tasks.md`, fix, re-review changed files only. After 3 cycles on the same area, stop and ask.
6. **Quality gates** — read `AGENTS.md` § Commands and run them in the documented order. Fix failures and re-run. If commands are not documented, ask the user.
7. **Report** — progress, completed tasks, next step. Archiving is a separate step.

## Guardrails

- Never reinterpret or regenerate the tasks in `tasks.md`.
- A task that produced zero file edits is not complete.
- Pause on unclear tasks, design issues, or errors — never guess.
- Touch only files in the task scope; no drive-by improvements.
- Update the checkbox immediately after each task.

$ARGUMENTS

## Models

Read the `models` block in `openspec/config.yaml` before delegating. When `mode` is
`preset` or `per-task`, pass that agent's model on the Agent call; when it is `off`
or `unset`, pass nothing and let the agent inherit the session model.

End your report with one line naming what ran where, so the setting is visible
without reading config:

```
models: reviewer=opus (mapping), explore=haiku (mapping)
```

Print the footer in every mode. In `off` and `unset` it reads `(inherited)`.
