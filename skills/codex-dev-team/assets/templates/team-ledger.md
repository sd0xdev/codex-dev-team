<!-- SPDX-License-Identifier: MPL-2.0 -->
# Team ledger: <shared task>

Use only for shared data/contracts/service dependencies; reuse equivalent records. Store outside product repos and outside the helper's dedicated runs-root. The lead PM assigns the Responsible PM; that PM maintains the rest of the row. Keep only current pointers here; raw evidence stays at its original location. No credentials or transcript copies. Use timestamps with timezone.

## Shared outcome and canonical references

- Lead PM / ledger maintenance owner / direct or delegated coordination and reason:
- Goal / non-goals / integration AC IDs:
- Integration verification owner:
- Target contract revision and canonical location / maintenance owner:
- Shared data responsibility table + write/query/async maps: location / owner / document revision:
- Repo durable handover notes (per repo):
- Current integration record / exact combination ID / acceptance state:
- Last reconciled at / by:

## Devs (one row per Claude dev; link mission/handoff rather than copying them)

| Dev / task | Responsible PM | Repo / worktree | Allowed paths / excluded or shared writers | Dependencies | Adopted contract | Current run / original metadata | Latest handoff | Code revision + dirty fingerprint ref | Deployment version (if applicable) | State / blocker / next action | Last checked |
|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | |

For each current run (snapshot for recovery; verify against original metadata before dispatch):

- Dev / waiting method and next check:
- Shared checkout only: execution host / physical worktree root / agreed checkout coordinator / active or queued write scope (including Git operations):
- On transfer: outgoing release and incoming acknowledgment / dirty-index and background-writer evidence / final check time (link the handoff):
- Main Claude conversation identity / last delivered mission / queued unsent revision / sends with unknown outcome / PM handover state:
- Host / run directory, or native session record / predecessor run if resumed:
- Claude session ID / owned tmux socket / pane:
- Observed process and RC state, or user's recorded non-RC choice / observed at:
- Effective readiness status / plugin version + scope / original evidence / checked at:
- User-selected model + optional effort / actual observed model / permission mode and other launch limits:
- Existing authorization reference and scope (including external actions); no implied expansion:

## Contract changes and evidence impact (append history)

| Change ID / state | Old → new contract / source and semantic change | Affected owners / dependencies | AC + evidence IDs needing revalidation | Unaffected checks and rationale | Notification per owner: queued / delivered / acknowledged, run/session, time, mission ref | Replacement handoff / integration record | Open action / owner |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

Keep old outcomes intact; mark their applicability to the new target separately. Do not mark a contract adopted until the owner confirms it with a handoff/evidence. Queue updates until the safe dispatch conditions in orchestration are met.

## Recovery checkpoint

- Verified current owners / identity and version discrepancies:
- Current vs historical evidence pointers / open revalidation:
- Pending deliveries and exact next action per owner:
- Repo/setup changes requiring renewed readiness readback:
- Missing information or blocked decisions / responsible owner:
