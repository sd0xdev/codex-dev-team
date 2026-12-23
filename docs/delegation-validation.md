# Delegation and session continuity validation

Date: 2026-12-23. Release target: v0.5.0, based on v0.4.1 (`ee5e7ea`). Scope: delegation, PM and dev changes, session checks and recovery, stage boundaries, and design/implementation choices. This is a **document walkthrough plus offline tests**, not a live multi-PM or paid Claude run.

## Scenario walkthrough

Each scenario was traced through the instructions a PM would load, starting from [SKILL.md](../skills/codex-dev-team/SKILL.md).

| Scenario | Outcome under the instructions |
|---|---|
| A delivered feature needs a one-line follow-up | It stays with the original dev. No new conversation, sub-PM or ledger. |
| A lead PM manages one dev directly and a sub-PM manages two | Three ledger rows. Each names one responsible PM, who alone dispatches and waits for that dev. |
| A PM is replaced while its dev is working; one revision is queued and one send has an unknown outcome | Claude keeps running. The outgoing PM stops waiting and dispatching. The incoming PM checks both items before sending; the unknown one is not resent without evidence that it never arrived. |
| A different Claude dev must take over | Foreground and background writes stop first. The handoff fixes the revision, uncommitted content and verified version; later edits need fresh evidence. |
| Two devs work on a client and its API | They may exchange a contract revision and its evidence through an authorized channel at a safe time. A contract change or new work still goes through their PMs. |
| Three recorded sessions need a check and nothing has changed | One probe query. The PM does not reread transcripts, panes or old evidence. |
| The status query fails, or a session is absent from a successful query | `unknown` and `not_found` stay distinct. Neither permits a resend or replacement session. |
| A native read-only session is continued after it exits | Its recorded model, permission mode, tool and MCP limits are passed again and read back. An unknown limit is resolved before resuming. |
| The machine restarts during a task | Host and processes, Git state, last dispatch and actual writes are compared first. A missing checkout or receipt is investigated, not recreated. |
| A dev reports a blocker | It names the step, attempts and limit. The PM supplies information, or performs that one step only if all conditions hold, then hands back. |
| The user wants Claude to design and Codex to implement one screen | The design is handed over, Claude stops writing that scope, and Codex becomes its only implementer. With no choice, Claude does both. |

## Offline tests

The probe tests use fake `claude`, `tmux` and `ps` programs. They cover the documented status values, unrecognized values, failed and unsupported queries, duplicate rows, a batch query that reveals no other session, draft detection, a pane belonging to another process, and invalid arguments. The runner, waiter and model policy code is unchanged.

Observed locally on Python 3.9 and 3.12: **74 runner, waiter, model policy and probe tests and 7 installer tests passed**. An isolated installation upgraded v0.4.1 to this version, refused to overwrite without `--update`, kept a backup of a local change, and matched the source.

Run the suites as described in the [README](../README.md#limits-and-validation). CI and the installation from the published tag are recorded with the release.

## Compatibility and limits

- The status fields follow the public [agent view documentation](https://code.claude.com/docs/en/agent-view#list-sessions-as-json). With Claude Code 2.1.355, one live check read a busy interactive session and an absent UUID correctly. Other readings were exercised only offline.
- Draft detection reads visible terminal text, so an unfamiliar layout still needs inspection.
- Sub-PM delegation, PM handover, messages between devs, native continuation and recovery after a restart were not run live.
