# Orbit native upgrade — testing and delivery record

## Implemented architecture

- Tauri 2 Windows window; packaged local frontend, Python runtime and actual model resources.
- Allowlisted Rust command → private stdin/stdout Python protocol. No browser launch or HTTP listener in the native edition.
- Original intelligence APIs, original optimizer, original HTTP frontend and legacy data retained.
- Independent workspace/team registry and team databases; version guards, migration copy and transactional restore with safety backup.

## Completed checks (18 December 2026)

| Check | Observed result |
|---|---|
| Original plus expanded pytest suite | 31 passed locally |
| Dynamic members, archive/reassign/restore | Passed |
| Team/task isolation and cycle rejection | Passed |
| Working days, breaks, capacity and prerequisite placement | Passed |
| Cross-member dependencies; incomplete external plans cannot release a dependent | Passed |
| Manual overlap/capacity validation | Passed |
| Restore atomicity and archived/deleted-task history | Passed |
| Legacy SQLite migration and session/profile preservation | Passed |
| Refusing unsupported future schema | Passed |
| Demo: 4 teams, 20 members, 48 tasks; training isolation and rejecting cross-mode backup restore | Passed |
| Explanation fields without fabricated probabilities | Passed |
| Redesigned frontend with real models | Passed using Chromium with a test-only transport bridge |
| Onboarding, task edits, correction, accepted plans and actual work | Passed |
| Every navigation item, predictions and dark-theme contrast | Passed |
| Team create/edit/switch isolation and member archive/reassign/restore through UI | Passed |
| Kanban drag and calendar drag-to-review | Passed |
| JSON backup restore, demo reset/exit and page reload | Passed |
| JavaScript page errors during walkthrough | None |
| Real-model stdin/stdout protocol; save/plan/apply, demo isolation, process shutdown and reopening actual records | Passed locally |

The frontend walkthrough tests real Python operations, replacing only native transport. It is not a claim that Chromium is required by the installed app. `tests/desktop_walkthrough.py` is optional developer tooling and uses temporary records/models. Windows-native compilation, installation, WebView IPC, relaunch and uninstall are independently gated by the native GitHub Actions workflow; its final run result must be consulted before calling an installer verified.

## Feature coverage

Implemented: nine navigation views; light/dark themes; workspace/team create/rename/archive/restore; team-local dynamic member records and skills; individual capacity, working days, hours, breaks and unavailable dates; six task states; title/description/tags/notes/start/deadline/priority/dependencies; list/board/calendar; search/filter/bulk edits; automatic plan preview/accept; manual sessions; drag-and-drop with validation; daily/weekly/monthly and member calendar filters; actual start/finish tracking; workload/history charts; rule-based assignment suggestions; model-input explanations; isolated editable demo with guided walkthrough; local team JSON backup/restore, CSV exports; existing candidate/explicit-approval model loop.

## Limits that remain

- **Predictive validity remains weak.** The bundled delay model has internal CV R² about 0.039; task-type validation accuracy was about 67%. No completion/delay probability classifier or calibrated confidence interval exists. The UI explicitly displays insufficient data. Calendar completion is a calculation from accepted effort, not a validated completion-date model.
- The planner is a constrained greedy heuristic. It cannot guarantee optimality or that people will complete work. Ten-minute inter-session breaks and 25% delay slack (capped at 30 minutes) are stated rules.
- Member identities are local to a team, so cross-team availability and linked multi-team identities are not modeled. No cloud synchronization or shared remote login. Common multi-member meeting-slot search is not implemented; a Meeting task has one assigned owner.
- Team JSON restores only data, not model binaries or pending candidate artifacts. Approved models are shared across local teams.
- Demo history is synthetic and labelled; demo model retraining is disabled. Workload charts are planning measurements, not employee ratings.
- Avatar initials/colors are supported; uploading photographs is not implemented. The member form exposes one daily break, while the backend accepts up to eight.
- Local data is retained intentionally on uninstall. Full OS restart, hardware diversity, accessibility audit and Windows 10 physical-machine checks require separate field validation; application relaunch is not an OS reboot test.
- Installer is unsigned. No code-signing certificate or automatic update service is provided. It must not be described as certified commercial production software.

## User instructions

Use the native release's setup executable. Install for the current Windows user, then launch Orbit from the Start Menu or desktop. Choose **Create My Workspace** or **Explore Demo**. Core use is offline. Use Settings → Export team JSON before bulk changes. Uninstall from Windows Settings; user records remain available for a later installation.

## Release publication boundary

An earlier native installer run (50227046486) passed compilation, installation, model/demo launch, relaunch and the uninstall checks, then GitHub denied release creation with HTTP 403 (resource not accessible by integration). Its installer was retained by Actions. This is a publishing-permission failure, not a failed application launch. Future workflow versions keep public publication optional after the validated installer artifact is uploaded. The latest revision's native validation is recorded separately when complete.

Installer packaging now uses NSIS zlib compression. The original LZMA compression step took over 12 minutes in the first native build. This changes packaging speed/size, not model behavior or application data. The selected installer still goes through native installation and IPC checks.

## Final selected Windows build

- Run: https://github.com/Procastinauts/Fullmetal/actions/runs/50230622789
- Application source commit: `307c12eeb41dce789f9c58489d622dbbd7ff553e`.
- Windows runtime/dependency preparation and regression tests: passed.
- Tauri compilation and NSIS installer creation: passed.
- Installing the selected installer, native window/real frontend IPC/model/demo/prediction checks, two launches, desktop shortcut and uninstall/retained-data checks: passed. The uninstall check verifies the uninstaller exit code and retained data directory; it is not an exhaustive filesystem audit.
- Public release publication: **succeeded** on this final run despite earlier HTTP 403 failures.
- Release: https://github.com/Procastinauts/Fullmetal/releases/tag/orbit-native-6
- Installer: `Orbit_0.2.0_x64-setup.exe`, **760,600,112 bytes** (approximately 761 MB). Download and run this installer; extraction is unnecessary.
- Actions backup artifact: ID 17197213219, ZIP digest `sha256:9da1c0f592a6ab8072e5818eda76fd9819a331e563c7ad0c4062b0c461af0743`.

Open Orbit from the Start Menu or desktop after installing. Choose Explore Demo for the guided tour, or Create My Workspace for your own records. No browser, terminal, Python installation or paid API is needed for normal use.

Additional practical limits: planning horizons are capped at 90 days and individual task estimates at 1,440 minutes; split larger projects into tasks. Weekly capacity charts are estimates based on declared capacity/sleep/workdays, not a complete free/busy forecast. The native edition is delivered as an installer, not a separate portable folder. The original browser edition remains preserved in the repository and earlier release.
