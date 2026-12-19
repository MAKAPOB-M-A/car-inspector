Archive a completed OpenSpec change below: move it from `openspec/changes/` to `openspec/changes/archive/`. The full procedure lives in `.github/skills/coograph-archive/SKILL.md`. Follow it exactly.

## Steps (summary)

1. **Identify the change** from `$ARGUMENTS`; with no argument list active changes and ask the user — never auto-select.
2. **Check task completion** — count `- [x]` and `- [ ]` in `tasks.md`; warn and get confirmation if any task is incomplete.
3. **Assess delta specs** — compare `specs/<capability>/spec.md` against `openspec/specs/<capability>/spec.md`, show what would change, and ask whether to sync before archiving.
4. **Archive** into `openspec/changes/archive/YYYY-MM-DD-<slug>/`; fail clearly if the target already exists — never overwrite.
5. **Report** change, target, spec sync result, task state.
6. **Offer a retro** — `python3 .github/retro/retro.py --status`; skip silently if the file is missing, ask the one retro line only on exit 0, say nothing on any other code.

## Guardrails

- Never auto-select a change.
- Never archive past incomplete tasks without explicit confirmation.
- Never overwrite an existing archive directory.
- Do not run the retro yourself.

$ARGUMENTS
