# ProjectScanner Agent Instructions

<!-- DREAMOS_SHARED_CONTEXT_START -->
## Dream.OS shared context

For Dream.OS-managed work in this repository:
- Read the [canonical check-in instructions](https://github.com/Victor-Dixon/DreamVault/blob/master/runtime/docs/swarm_checkin_001.md) and the [shared swarm desk](https://github.com/Victor-Dixon/DreamVault/issues/228) before source edits.
- Post/update your own unique-session check-in with this repo, existing branch, full HEAD, exact write scope, evidence and next action. Resolve overlapping scopes before writing; update the same check-in at handoff/closeout and return its URL.
- [DreamVault](https://github.com/Victor-Dixon/DreamVault) holds shared governance/context; this repo's local instructions, PRD and task surfaces still govern project work. Read shared context through already-authorized access; do not copy the brain into this repo.
- Shared context grants no new repository, deployment, deletion, trading or client authority. Do not publish credentials, private client source, personal data or raw sensitive logs to the desk.
- Follow the [canonical autonomy and authority contract](https://github.com/Victor-Dixon/DreamVault/blob/master/docs/governance/DREAM_OS_COMPLETION_DOCTRINE.md#autonomy-and-authority-system-wide-contract) after its adoption ([pending reconciliation PR #435](https://github.com/Victor-Dixon/DreamVault/pull/435)). PROCEED resumes existing authorized work without renewed approval; GAS conveys actionable work, not a credential. Validate the applicable grant and required ownership; never infer a lease or expand scope.
- If required Brain access fails, report COORDINATION_BLOCKED with the actual error for affected unknown-authority work. Use existing authorized fallback evidence and continue independent work with verified authority. Do not fabricate a check-in, claim, or another session's acknowledgment. Preserve protected runtime admission, review, CI and production gates.
- Standalone product use remains independent of Dream.OS/cloud access. This pointer applies when work is explicitly coordinated through Dream.OS; it does not enroll a service or activate an agent.

<!-- DREAMOS_SHARED_CONTEXT_END -->

Last synchronized: 2026-08-13

## Project identity

ProjectScanner is repository scanning and inventory intelligence tooling. It belongs to the software repository analysis domain and exists to produce machine-readable evidence about local and GitHub repositories before cleanup, consolidation, promotion, or automation decisions.

## Source of truth

- Canonical scanner source: `src/core/projectscanner/`.
- Domain model: `docs/DOMAIN_MODEL.md`.
- Repository audit: `docs/REPOSITORY_AUDIT.md`.
- Requirements: `PRD.md`.
- Roadmap: `ROADMAP.md`.
- Canonical task list: `MASTER_TASK_LIST.md`.
- Verified completed history: `MASTER_TASK_LOG.md`.
- Current handoff: `NEXT_UP.md`.
- Historical overlay experiment: `archive/untracked_overlay_20260505/`.

## Working rules

- Do not create parallel scanner engines. Extend or fix `src/core/projectscanner/` for scanner behavior.
- Do not describe incomplete features as shipped. Mark uncertain items as Unknown.
- Keep documentation synchronized when behavior, contracts, or status change.
- Prefer tests before changing snapshot, ingestion, scanner output, or public CLI behavior.
- Preserve generated/runtime scan outputs only when explicitly promoted; otherwise treat them as disposable artifacts.
- Avoid editing archived overlay files unless the task explicitly asks for archive work.

## Verification

Current regression gate:

```bash
pytest -q
```

## Standard Repository Working Contract
1. Read `AGENTS.md`, `NEXT_UP.md`, `MASTER_TASK_LIST.md`, `MASTER_TASK_LOG.md`, any repo SSOT/state manifest, branch/HEAD, and relevant tests before editing.
2. Work one bounded lane with explicit **TARGET, ACTION, VERIFY, COMMIT**. Do not mix unrelated cleanup, features, migrations, or speculative rewrites.
3. Use Fast TDD: smallest acceptance/contract test, smallest safe change, targeted verification, then broad verification.
4. When repo state changes, update `NEXT_UP.md` and `MASTER_TASK_LIST.md` in the same lane, plus the execution-state SSOT when present.
5. Append `MASTER_TASK_LOG.md` only after verification proves closure. Never record planned or merely implemented work as completed.
6. For non-trivial work, create/update `runtime/tasks/*.yaml` with objective, scope, acceptance, verification, holds, and next lane when supported.
7. Trust but verify: targeted tests, repo validators, `git diff --check`, and final status/diff review. PASS/COMPLETE/promoted/merged claims require evidence.
8. Salvage before destructive cleanup. Classify variants/donor material before delete/reset/rewrite; preserve canonical scanner source unless evidence proves it stale.
9. End code or repo-structure work with a clean scoped commit. Planning-only work still requires synchronized task surfaces and verification.
10. Leave the next executable step in `NEXT_UP.md` with its verification gate so the next agent does not rediscover the lane.

### Canonical Planning Names
Fleet-standard root planning files are `NEXT_UP.md`, `MASTER_TASK_LIST.md`, and `MASTER_TASK_LOG.md`. Legacy aliases or nested policy notes must not become competing execution authorities.
