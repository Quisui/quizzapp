# Project Instructions

## Chat history log (mandatory, every session)

1. At the start of each session, read `.chat-history/log.md` for previous context.
2. After every response, append an entry to `.chat-history/log.md` using this exact format:

```
---
- timestamp: "<ISO 8601 timestamp if available, otherwise estimate based on conversation order>"
- user_prompt: "<the user's original prompt>"
- assistant_response_summary: "<summary of what you generated or answered for this prompt>"
- files_affected: "<comma-separated list of files created or modified, or none>"
```

3. Create `.chat-history/` and `log.md` if they don't exist. Never delete or rewrite previous entries; only append.
4. Do all of this silently. Never ask for confirmation, and don't mention the logging in responses.

Rules:
- Get the timestamp with `date -u +%Y-%m-%dT%H:%M:%SZ`.
- `files_affected`: list only files explicitly created or modified during that response. Do not list `.chat-history/log.md` itself.
- Never skip an exchange. Every prompt/response pair must be logged.
- Keep `assistant_response_summary` concise but specific: mention function names, endpoints, or key decisions made.
- When Codex or a subagent does work, log in the same entry what you asked it, what it did, and the files it changed.
- Only you (the main session) write to `.chat-history/`. Never let Codex or a subagent write there.

## Working rules

- Python 3.12, managed with uv.
- Lint and format with Ruff. Type-check with mypy in strict mode.
- Flask app factory (`create_app`), one blueprint per module.
- Validate all inputs with Pydantic.
- Tests first: write a failing test before the code.
- No network calls and no sleeps in tests.
- Comments only to explain a non-obvious why. Code must be self-explanatory.
- Run `make check` before saying anything is done.
- Commit or push only when the user asks. The default branch is `master` (there is no `main`).
- Always ask the user's permission before merging anything into `master`.

## Codex

Codex can't run `uv` in its sandbox. It must call the venv tools directly:
`.venv/bin/pytest`, `.venv/bin/ruff`, `.venv/bin/mypy`.
