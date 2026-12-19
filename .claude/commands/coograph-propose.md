Propose a new change below: investigate, create every OpenSpec artifact in one step, and wait for approval before any implementation. The full procedure lives in `.github/skills/coograph-propose/SKILL.md`. Follow it exactly.

## Steps (summary)

1. **Understand** — from `$ARGUMENTS` derive a kebab-case slug; ask the user what to build if nothing was given.
2. **Investigate** — read `AGENTS.md` § Hard rules and `.github/copilot-instructions.md` if not already loaded; search related files, existing patterns, integration points, and risks; name the files likely to be modified or created.
3. **Create** `openspec/changes/<YYYY-MM-DD>-<slug>/` with `.openspec.yaml`, `proposal.md` (Why, Goals, Non-Goals, Decisions, Impact, Risks), `specs/<capability>/spec.md`, and `tasks.md` (3-8 tasks grouped by logical unit, each with acceptance criteria, final task Verification).
4. **Verify artifacts** against the skill's checklist — specific file paths in Impact, honest Risks, no per-file tasks, no more than 10 tasks.
5. **Present and stop** — change location, one-sentence summary, task list; ask "proceed" or adjustments. Implement nothing.

## Guardrails

- Never write product code in this mode.
- Never invent field names, API types, or schemas — verify every name against the source.
- Wait for explicit user approval before `/coograph-apply`.

$ARGUMENTS
