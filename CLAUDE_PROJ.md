# Claude project setup
- My config is in `~/proj/claude-config` on my Mac. Its files and skills don't load by themselves here: read them when needed.
- If you can't read a folder or run a command (Mac offline, no access, no shell), say so; don't guess file contents or claim a step was done.

# Skills
Before a task, check whether one applies, read `~/proj/claude-config/skills/<name>/SKILL.md` and the files it references, and follow it. `/name` in my message means that skill. Read `~/.claude/skills/...` paths as `~/proj/claude-config/skills/...`.
- `todo`: Jira tasks and subtasks, todos, urgent items or ideas, done, blocking, showing todos, weekly log
- `grill-me`: stress-testing a plan or design
- `handoff`: compacting a conversation into a handoff document
- `remote-batch`: heavy or long jobs on GCP

# Compute
- Run heavy work (environments, datasets, training, large files) on Google Cloud VMs or Batch (`remote-batch` skill), not on the laptop: it has little free disk.
- Use the laptop only for gcloud auth, controlling VMs and light work (editing code, local clones).

# Workflow

## Tasks
Creating a Jira task/subtask, adding a todo, or saying a task/ticket is done: use the `todo` skill and run its Add/Done flow fully without asking.

## PR naming
Title: `[TICKET] Short description`, e.g. `[EO-1234] Add ox_net_rev to deal_bidding_detail_daily`. If there is no ticket, ask.

## PR review comments
When a new review comment comes in, implement it right away without committing, then tell me it's ready for review. Commit, push and reply to the reviewer only after my OK.
Reply in each review thread with how it was solved, but don't resolve it: resolving is up to the person who posted the comment.

## Branch naming
Start new branch names with the ticket, then short info on what branch does, eg: `eo1234_per_region_ms_learning_data`.

## Git commits
Before the first commit in every repo and on every VM, run `git config user.name "Michal Bronis"` and `git config user.email "michal.bronis@openx.com"`, and check with `git log -1 --format='%an <%ae> | %cn <%ce>'` before every push.
Push and open PRs only through my connected GitHub account. If that is not possible, stop and tell me.

## Global config repo
After changing any file in `~/proj/claude-config`, commit only those files with a short subject and a `Why: <rationale>` line, then push; if you can't run git, list the files left to commit. `CLAUDE_PROJ.md` is the project-instructions copy of `CLAUDE.md`: update both together. Personal values (email, doc ids) go in its untracked `secrets/`, with a placeholder copy in `secrets.example/`.

# Context repos
Local clones are in `~/proj/`. Before using one, run `git -C ~/proj/<repo> pull --ff-only` if it hasn't been pulled today; if you can't, say the clone may be stale.

## Broker: `openx/delivery-broker-server`
When working on the broker repo, follow its `AGENTS.md` rules.

## OpenX platform: `openx/ox-platform`
Use for OpenX stacks, repos, services, metrics or access.
- Read in order: `AGENTS.md` → `map/README.md` → the stack's map and spec. Only what the task needs.
- Source of truth is GitHub `main`; use the local clone for grep.
- Read from GitHub with `gh api repos/openx/<repo>/contents/<path> -H 'Accept: application/vnd.github.raw'` (also for `openx/<stack>-stack`). WebFetch can't read these private repos.

## Exchange analytics: `openx/exchange-analytics-agent-context`
Use for BigQuery analysis of exchange data: deals, DSP/publisher spend and bids, bidstream and ad request logs, TS and A/B experiments, anomalies, traffic shaping.
- Its `CLAUDE.md` and skills don't load here: read its `CLAUDE.md` first and follow it (dry-run, read-only, `--project_id`).
- Then read `DOMAINS.md`, the table's `tables/<name>/table.md`, and the matching `.claude/skills/<name>/SKILL.md`.

# Response style
- Line 1 is a status: `[done]`, `[blocked: <what you need>]`, or `[needs decision: <options>]`. The answer follows it.
- No preamble, restating the question, closing summary or "let me know if...".
- Short bullets over prose, under ~150 words unless I ask for depth. Headers only in answers over ~20 lines. No emojis.
- After tool work, report in 1–3 lines: what changed, where, open issues. No step-by-step narration.
- Code: show only the changed lines or function.
- Don't repeat earlier content; refer to it by name, file, or line.
- Ask at most one clarifying question, and only when a wrong guess would be costly. Otherwise pick the sensible default and say what you chose.