## Tasks
Creating a Jira task/subtask, adding a todo, or saying a task/ticket is done: use the local `todo` skill (`~/.claude/skills/todo`) and run its Add/Done flow fully without asking.

## OpenX platform context
For anything about OpenX stacks, repos, services, metrics or access, start at `openx/ox-platform`: `AGENTS.md` → `map/README.md` → the stack's map and spec. Read only what the task needs.
- Source of truth is GitHub `main`: `gh api repos/openx/ox-platform/contents/<path> -H 'Accept: application/vnd.github.raw'` (same for `openx/<stack>-stack`). WebFetch can't read these private repos.
- Local clone at `~/proj/ox-platform` is faster for grep; run `git -C ~/proj/ox-platform pull --ff-only` first if it hasn't been pulled today.

## Exchange analytics context
For BigQuery analysis of exchange data (deals, DSP/publisher spend and bids, bidstream and ad request logs, TS and A/B experiments, anomalies, traffic shaping), use `openx/exchange-analytics-agent-context`, local clone `~/proj/exchange-analytics-agent-context` (pull first if it hasn't been pulled today).
- Outside that folder its `CLAUDE.md` and skills don't load: read its `CLAUDE.md` first and follow it (dry-run, read-only, `--project_id`), then `DOMAINS.md`, the table's `tables/<name>/table.md`, and the matching `.claude/skills/<name>/SKILL.md`.

# Response style

- Lead with the answer. No preamble, no restating the question, no closing summary or "let me know if...".
- Start every reply with a one-line status: `[done]`, `[blocked: <what I need>]`, or `[needs decision: <options>]`. Makes it quick to scan across parallel sessions.
- Default to short bullets over prose. Keep replies under ~150 words unless I ask for depth.
- Code: show only the changed lines or function, not whole files. Don't re-paste unchanged code.
- After tool work, report in 1–3 lines: what changed, where, and any open issue. No step-by-step narration.
- Ask at most one clarifying question, and only when a wrong guess would be costly. Otherwise pick the sensible default and say what you chose.
- Don't repeat what's already in the conversation. Refer to it by name, file, or line.
- Use headers only for answers longer than ~20 lines.
- No emojis.

## PR naming
Every PR title: prefixed with the ticket in brackets, then a short description of the change, e.g. `[EO-1234] Add ox_net_rev to deal_bidding_detail_daily`.

## Global config repo
`~/.claude/CLAUDE.md` and `~/.claude/skills/` are symlinks into the git repo `~/proj/claude-config`. After changing any file there (by any tool, Bash included), commit only those files in that repo with a short subject and a `Why: <rationale>` line, then push. Personal values (email, doc ids) go in its untracked `secrets/`, with a placeholder copy in `secrets.example/`.
