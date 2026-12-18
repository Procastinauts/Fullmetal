# Orbit native desktop upgrade

## Preservation and architecture

The existing Mark 1 public APIs, saved-model import paths, HTTP prototype, three models, original frontend and original optimizer remain. Service now accepts an optional dynamic owner set; the default retains the original four identities. Existing tests continue to exercise that path.

The native application uses Tauri 2 with bundled local HTML/CSS/JS. One allowlisted Rust command communicates with a private Python child over stdin/stdout; no HTTP server, localhost page, browser launch or arbitrary shell command is exposed. Python startup/model logs go to a local log. Closing the window terminates the child. Models and records live in writable user data, separate from installed binaries.

`workspace_core` adds registry/workspace/team records, a separate SQLite file per team, dynamic members, task metadata, a constraint-aware planner, explanations, workload analytics and team JSON backups. The original scheduler remains available through the original application. The new planner uses the existing real delay model and explicit planning heuristics; it adds workdays, availability, breaks, topological dependencies and existing-session constraints. It does not claim global optimality.

The original `tasks.sqlite` is copied into an imported workspace on first native launch. The original is retained. Demo data lives in a separate `demo` subtree; resetting it cannot delete real team files. Demo model training is blocked.

## Truthful predictions

RidgeCV predicts delay minutes; embedding models suggest task type/difficulty. The app does not have a calibrated completion/delay probability model or uncertainty intervals. Those fields display **Insufficient data**, never fabricated percentages. Calendar completion is calculated from accepted scheduled effort, not a statistically validated date forecast. Risk labels and assignment suggestions are labelled rule based. Historical observations, estimates and recommendations are distinguished.

## Data and limitations

Team backups contain members, settings, tasks, sessions and historical observations, not executable pickle models or training candidates. Restore validates in an isolated database and creates a SQLite safety copy before a transactional replacement. Registry schema is versioned. Members/teams/workspaces are archived, not erased, preserving history. Membership is team-local; linked identities across teams and cross-team availability are not supported. Organization totals are comparisons, not a shared calendar.

No cloud login/synchronization, employee rankings or production accuracy claims. Windows installer is unsigned. Actual machine restart and clean uninstall/reinstall must be distinguished from automated launch/reopen tests. See the testing report for checks actually run and remaining limitations.
