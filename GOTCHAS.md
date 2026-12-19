# Gotchas

Traps learned the hard way: one `##` entry per trap, short, current. Never
always-loaded. In Claude Code a hook shows an entry when you edit a file under
its `paths:` or run a command containing one of its `commands:`. Other tools
reach this file through the routing table in `AGENTS.md`.

Add an entry when a fix needed knowledge the code does not show (an environment
quirk, a deploy setting, an error message that points the wrong way). Keep each
entry under 800 bytes. Remove an entry when its `paths:` stop matching anything;
`/coograph-retro` proposes that for you.

Format (`Symptom`, `Cause`, `Fix / rule`, `paths`, `confirmed` are required;
`commands` is optional):

```markdown
## expo-export-ignores-shell-env
- **Symptom:** `expo export` builds with the old API URL after `export API_URL=...`
- **Cause:** `.env` wins over the shell for `expo export`.
- **Fix / rule:** change `.env.production`, never the shell.
- **paths:** `apps/mobile/**`, `app.config.ts`
- **commands:** `expo export`
- **confirmed:** 2026-10-01
```

<!-- Entries below this line. -->

## editable-install-required-for-paths
- **Symptom:** на ВМ бот ищет `data/` рядом с `site-packages` и падает с `ScheduleError` или `StorageError`.
- **Cause:** `PROJECT_ROOT = Path(__file__).resolve().parents[2]` (`src/car_inspector/config.py:15`); при обычной установке `config.py` лежит в `site-packages/car_inspector`, и `parents[2]` — не корень проекта.
- **Fix / rule:** на ВМ ставить только `pip install -e .` — это делает `deploy/install.sh`; не заменять на `pip install .`.
- **paths:** `deploy/**`, `src/car_inspector/config.py`
- **commands:** `install.sh`, `pip install`
- **confirmed:** 2026-12-19
