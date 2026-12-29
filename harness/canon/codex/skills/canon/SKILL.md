---
name: canon
description: "Route engineering design, architecture, refactoring, API evolution, static analysis, and release tasks to Canon L0 principles, L1 conditional routing, L2 stack guides, and workspace overlays."
---

# Canon

Apply Canon's 3-tier engineering handbook (`L0` principles, `L1` routing, `L2` active conventions and stack guides) to the current task.

## Workflow

1. Read [principles/README.md](../../principles/README.md) (`L0`) and [routing.json](../../routing.json) (`L1`).
2. Check the current workspace for project overlays (`docs/routing.json`, `docs/terms.md`, and repository `AGENTS.md`). When the workspace defines `docs/routing.json`, combine its project routes with the bundled `routing.json` routes.
3. Match the user's task against route `when` conditions and scopes (`backend`, `mobile`, `kotlin`, `web`, `coroutines`), then read only the matching `L2` documents from the plugin (`../../guides/`, `../../conventions/`) and the workspace overlay.
4. When the task involves naming, testing, documentation writing, general static analysis, or library versioning, open [conventions/README.md](../../conventions/README.md) and read the matching rule file.
5. State which `P-01` through `P-06` principles and which `L2` guides govern the task before editing or reviewing code.

## Bundled Tools

- Convention and routing checks: [tools/conventions/build.py](../../tools/conventions/build.py)
- Compose and SwiftUI static call-graph DFS report: [tools/ui-dfs/inspect-ui-dfs.py](../../tools/ui-dfs/inspect-ui-dfs.py)
