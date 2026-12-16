---
name: todo
description: Use when I ask to create a Jira task or subtask, add a todo, urgent item or idea, say a task or ticket is done, block or activate an item, show or review my todos, sync todos from Jira, or log the week (/todo). Runs add and done end to end across Jira, my todo list and the weekly DONE log.
context: fork
agent: haiku-runner
background: false
---

# todo

Read `reference.md` (same folder) before any edit to the doc: ids, layout, item and log formats.

## Runs without asking (report the result in one line)

**Add**: `create a Jira task/subtask …`, or `urgent|todo|idea [project] …`
1. If a ticket is wanted: create the Jira issue (project EO unless named; subtask under the given parent).
2. Add the item to the todo tab with the key if any: urgent → !urgent, todo → active (default), idea → idea.

**Done**: `<task/ticket> is done`, `done … [skip]`
1. Move the item to done in the todo tab.
2. Add the entry under this week's Monday heading in the weekly DONE log. Skip only on `skip`.
3. Transition the linked Jira ticket to Done. No key: log as `[no-jira]`, skip this step.

## Other commands
| Command | Action |
|---|---|
| `block … on <who>` | move to waiting, append `· on <who>` |
| `activate …` | move to active |
| `show todo\|<project>\|urgent` | read the tab, print (format below) |
| `review` | stale (>14d), missing owner or tag, overdue, due ≤2 days |
| `sync jira` | import In Progress → active, Blocked → waiting; To Do/Backlog only when asked |
| `log week` | draft DONE entries for the week, ask before inserting |

Read the tab before answering. Edit only on these commands.

## Output
Indented plain text, no html:
```
active
    [onnx]
        - 11/13 eo-1954 optimize inference times
```
Omit !urgent when empty; idea and done show "—" when empty. One footer line only for issues (tags missing from projects, waiting without <who>, stale >14d).
