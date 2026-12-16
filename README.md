# claude-config

Global Claude Code config: `CLAUDE.md`, `skills/` and `agents/`, symlinked into `~/.claude`.

## Setup on a new machine

```bash
git clone https://github.com/mibronis/claude-config ~/proj/claude-config
ln -s ~/proj/claude-config/CLAUDE.md ~/.claude/CLAUDE.md
ln -s ~/proj/claude-config/skills ~/.claude/skills
ln -s ~/proj/claude-config/agents ~/.claude/agents
git -C ~/proj/claude-config config core.hooksPath .githooks
cp -R ~/proj/claude-config/secrets.example ~/proj/claude-config/secrets   # then fill in real values
```

Also add the PostToolUse hook to `~/.claude/settings.json`:

```json
{"matcher": "Edit|Write|MultiEdit", "hooks": [{"type": "command", "command": "python3 ~/proj/claude-config/hooks/remind-commit.py"}]}
```

## Rules
- Every commit message needs a `Why: <rationale>` line (enforced by `.githooks/commit-msg`).
- Personal values live in untracked `secrets/`; `secrets.example/` holds the same files with placeholders.
