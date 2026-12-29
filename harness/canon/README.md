# Canon harness trees

This folder is generated from `principles/`, `conventions/`, `guides/`, `images/`, `routing.json`, `tools/`, `README.md`, `LICENSE`, and `plugin/`. Do not edit generated files by hand.

- `antigravity/` targets Antigravity (`agy plugin install ./harness/canon/antigravity`).
- `codex/` targets Codex via `.agents/plugins/marketplace.json`.
- `claude-code/` targets Claude Code via `.claude-plugin/marketplace.json`.

After editing sources, run `python3 tools/plugin/generate_harness_trees.py` from the repository root and commit the result.
