# Changelog

## 0.1.9 (2026-12-16)

**`kmem init` works from a `pip install`.** An installed `kmem` could not find its templates, so `kmem init` and `kmem notes adr` failed on every install except the plugin's own source tree. `scaffold.py` looked for them two folders above the module. In the source tree that is `plugins/k-mem/`, which held `templates/`. In site-packages it is `lib/pythonX.Y/`, which holds nothing. And the wheel carried no templates anyway, because `packages.find` packs modules only.

The templates now live inside the package at `kmem/templates/`, next to `scaffold.py`, and `pyproject.toml` ships them as package data. The plugin's launchers and a pip install find them by the same path. `kmem doctor` reported the fault all along as `templates ... (MISSING)`.

Two new tests in `tests/test_packaging.py` build the wheel, check that it carries every template, install it into a fresh virtualenv and run `kmem doctor` and `kmem init` from there. Both fail on 0.1.8 for the reason above.

## 0.1.8 (2026-11-05)

**A note can name a ticket and go to the session that owns it.** A repo address still left the user choosing a worktree. `kmem handoff send --ticket ID` records the ticket, and the inbox and `list` show it. A second note for the same ticket and target joins the first while it is pending, so 2 sessions reporting one thing produce 1 note.

The handoff skill now routes such a note: the sending session reads the ticket log for the owning session and, if that session is live, sends it the file name with `SendMessage`. With no live owner, the note waits for the next new session.

Routing lives in the skill because `SendMessage` is a tool the model calls; there is no daemon. A test on a busy session sent one message each way: both waited for the end of the running tool call, and the session finished all 5 steps. `herdr agent prompt` arrived as a user message and `SendMessage` arrived marked as another session, so the skill forbids the first. A note must not carry the user's authority.

## 0.1.7 (2026-11-05)

**A handoff note now has one owner.** A worktree answers to its repo's name, so a note addressed to a repo reached every open worktree of that repo, with its full text. Nothing marked a note as taken. With 6 worktrees open on one repo, 2 sessions could start the same work, and the user had to catch it.

`kmem handoff claim NAME` moves a note from `pending/` to `claimed/` in one rename and records the owner. The rename decides the race: 8 parallel claims in the test produce 1 winner. The others exit 1 and name the owner. `kmem handoff release NAME` puts a note back, `archive` accepts a claimed note, and `list` and the inventory show claimed notes. The owner can claim again to read a note it lost to a compaction.

The inbox now prints the sender and subject only, so a session has to claim a note to read it. It also prints only on `startup` and `clear`. It used to print on `resume` too, which handed new work to a session in the middle of a task.

Behaviour change: a note no longer lands in a session's context by itself. The session tells the user what is waiting, and claims a note when asked or when it has no other task.

## 0.1.6 (2026-09-17)

**A command guard on Bash.** A session in another repo listed its own mistakes and every one was an absence claim drawn from an instrument that could not have shown otherwise: database variables unset on a machine with a database on the default port, then the tests called database-free; a 13-line registry listing piped through `tail -12`, then the missing line reported as absent; the ambient `python` and a generic command used where `CLAUDE.md` names the repo's interpreter and the repo's own index generator, which turned a green gate red twice. K-mem caught none of it, correctly for most of the list, since a spoken claim makes no tool call.

Two of those are Bash commands and a PreToolUse hook can refuse them before they run. `.claude/commands.json` declares what a repo pins (`python` -> `.venv/bin/python`, `kmem notes index` -> the repo's own generator) and which commands produce evidence that must be read whole. A bare pinned command is refused with the required form named. A declared evidence command piped into `head`, `tail`, `sed -n` or `grep -m` is refused. No declaration file, no rule; `"command_guard": false` in the config turns it off everywhere; the `DISABLED` marker allows and logs as it does for the gate. `kmem init` scaffolds an empty declaration.

**The gates now say when git will not carry them.** `.claude/adr_map.json` has had this hole since 0.1.0 and `.claude/commands.json` inherited it: a repo that ignores `.claude/*` as local agent state gets governance files that work on the machine that wrote them and are absent from every clone. The gate then allows every edit it used to refuse, with nothing to show why. `kmem init` warns when it writes a file git is already ignoring, `kmem doctor` fails the row for either file git will not carry, and the README says which lines to put in `.gitignore`.

There is deliberately no heuristic over other commands. Truncation is wrong only when the output is read as a complete list, which the command text does not reveal, so a repo names those commands instead. 33 tests, each refusal driving a command that would otherwise succeed.

## 0.1.5 (2026-09-17)

CI was red on the 0.1.4 release commit, on Python 3.13 only. The package was never affected: the packaging test built the wheel with `--no-build-isolation`, which borrows the ambient `setuptools`, and a fresh 3.13 environment no longer ships one. A real `pip install` provisions the backend from `[build-system] requires` and works on 3.13, verified in a clean venv. The test now builds the way a consumer does. No change to the library, the plugin, or any behaviour; 0.1.4 and 0.1.5 are the same code.

## 0.1.4 (2026-09-17)

Two defects a first consumer found, both of which made k-mem wrong about someone else's repo.

**`kmem notes index` no longer overwrites an index another generator owns.** A repo that already generated `decisions.md` with its own script keeps a start marker with its own attribution; k-mem looked for its exact marker, missed, and rewrote both the format and the preamble above it. Each tool's freshness check then called the other's correct output stale, which reads as a staleness bug rather than a collision, and the ADR write guard's checklist sent authors straight into it. `kmem notes index` now refuses and names the generator it found, `--force` takes the file over deliberately, `kmem audit` skips its freshness check instead of failing, and the write guard says "whichever generator owns it" rather than naming one.

**The skills name DevFlow's tools, not a server address.** `mcp__devflow__X` is the name a settings.json-wired server gets; a plugin-installed DevFlow is namespaced `plugin:devflow:devflow`, so 22 hard-coded mentions across 7 skills and commands were wrong for half of all installs. They now name the tool and let the model bind it. A test fails on any reintroduced prefix.

## 0.1.3 (2026-09-17)

DevFlow is no longer a declared plugin dependency. The install is three commands instead of two, and the README says so. The reason is a machine that already runs DevFlow from its own checkout: a declared dependency cannot be disabled or uninstalled while k-mem is enabled, so that machine ended up with two DevFlow servers on one state file, one of them missing the private overlay the other carries. The fresh-machine test installs DevFlow explicitly and still checks it loaded.

## 0.1.2 (2026-09-17)

The library is now pip-installable. `pip install "k-mem @ git+https://github.com/PyGuy2000/k-mem.git@v0.1.2"` installs the `kmem` package and the `kmem` console script from the same tree the plugin runs. Nothing about the plugin changes; the launchers under `plugins/k-mem/hooks/` still put `lib/` on the path themselves. This exists for a repo whose own tests or CI import the resolver, where a Claude Code plugin install is not available on the runner.

## 0.1.1 (2026-09-16)

Fixes from the first installs on a clean machine.

- The plugin manifest no longer declares `hooks/hooks.json`. Claude Code loads that file on its own, and declaring it again refused the whole plugin.
- DevFlow is listed as an https url source. A github source clones over SSH, which fails on any machine with no GitHub SSH key.
- The name check reads the whole final reply. A long reply lands as several transcript entries and only the last was checked, so a reply that had named the decisions was blocked.
- The CLI finds the data directory a session created, `~/.claude/plugins/data/k-mem-k-mem/`. It defaulted to `.../data/k-mem/`, so `kmem report` read an empty directory while the hooks wrote to the real one.
- The fresh-machine script reads plugin status per plugin and byte-safely, and the Docker image no longer rewrites git URLs, so it fails the way a stranger's machine fails.

## 0.1.0 (2026-09-16)

First release.

- Library (`kmem`): the context resolver with a disposable SQLite index, the decisions index generator, the notes archiver, four docs checks with self-expiring tolerances, the knowledge inventory, the gate evidence report. One config file under the plugin's data directory.
- Hooks: read-before-write gate (direct tools, MCP filesystem tools, Bash), decisions write guard, unevidenced-change sweep, decision name check, session-end guard, docs check, session start (first-run config, stale-checkout warning, handoff inbox, context packet, inventory).
- `kmem` command: init, doctor, resolve, index, status, edges, audit, report, inventory, notes, docs, handoff, intent-guard, install-git-hooks, hook.
- Skills: project-memory, handoff, update-project-docs, adr, quick. Commands: idea, park, portfolio, on-track.
- Templates for `kmem init`: the seven notes files, the map, the `CLAUDE.md` block, the decision template.
- `example/`: a governed repo to try on the first session.
- Marketplace with two plugins: `k-mem` and `devflow`.
