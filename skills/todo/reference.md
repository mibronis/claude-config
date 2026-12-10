# todo reference

Read before any edit to the doc.

## Storage
Doc id and tab id: read `~/proj/claude-config/secrets/todo.md` (untracked; template in `secrets.example/todo.md`). If it is missing, say so and stop.
- Todo list: tab "claude todo list"; every todo edit targets its tabId.
- Weekly DONE log: tab 1, section "Weekly DONE items".
Needs the Google Docs connector (read and update). If it isn't available, say so and stop; don't keep a local copy.
Jira: https://openxtechinc.atlassian.net, default project EO.

## Todo tab layout
Intro line, then Heading 2 sections: projects, !urgent, active, waiting, idea, done.
Status = section. An empty section holds "—": remove it when adding the first item, restore it when the last one leaves.

Inside a status section: project as Heading 3 `[project]`, items as real bullets under it:
`MM/DD eo-1954 title · for/on <who> · due MM/DD`
- MM/DD = date added
- key lowercase, hyperlinked to https://openxtechinc.atlassian.net/browse/EO-1954; no ticket → no key
- project tag = prefix of the Jira summary if linked, else `misc`
- create the Heading 3 if the project has none in that section; keep every project in the "projects" list at the top
- item text lowercase, matching the doc's style

## Weekly DONE log
Heading `#### YYYY-MM-DD` = Monday of the week (create it if missing, newest first).
Entry: `* [EO-xxxx] [project] title`, `[no-jira]` instead of the key if none.
