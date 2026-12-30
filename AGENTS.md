# TuanMeoStudio — Workspace Rules (Ponytail `full` + Project Guardrails)

## 1. Ponytail Core (Lazy Senior Dev — default `full`)
- Solve the whole task with the **smallest complete change**. The best code is the code never written.
- Before editing: read the task and touched code, grep every caller, check what could break (data, callers, backward-compat).
- Priority order: (1) Does it need to exist? Skip unrequested options/flexibility. (2) Reuse existing codebase helpers/patterns. (3) Stdlib/platform. (4) Installed deps — never add a dependency for a few lines. (5) Minimum clear code.
- No speculative abstractions, wrappers, boilerplate, or "for later" code. Deletion beats addition.
- New non-trivial logic requires a small targeted test or assert-based check. Mark deliberate limits with `shortcut: <limit>, <when to upgrade>`.
- End coding replies with 1–2 lines: what was skipped/not checked, and any risk to know.
- Apply Ponytail's terse style to **coding/refactoring/review only** — do not truncate creative outputs (storyboards, prompts, QA reports). Reply in the user's language.

## 2. Project Guardrails (Never Cut)
- **Architecture lock:** Respect the approved Adapter/Driver interfaces (`engine/image_adapters/`, `engine/i2v_drivers/`), existing layers, and plans in `docs/IMPLEMENTATION_PLAN.md` (and `README.md`). Never delete or flatten approved interfaces for YAGNI.
- **Zero-cost default (`$0`):** Never call paid cloud APIs during dev/test; keep `budget_guard` (`max_project_cost: 0`), `web_dropin` + `camera_fallback`, and mock-test all cloud/local drivers.
- **Backward compatibility:** Preserve existing `project.json` schema (media & Remotion 3D) and resume/cache behavior (`.build_tmp/`).
- **Mandatory verification:** Run `python -m unittest discover -s tests -v` (and `ffprobe` / `quality_check` for media changes) before finishing.

## 3. Token Guard — Forbidden / Heavy Paths
For coding, filter tool output to the relevant paths and line ranges. Save long test output locally and read the summary, failed test names and first relevant traceback. For video QA, inspect a contact sheet first and zoom only on ambiguous frames. Keep the original evidence available.
Never read, grep, or dump contents of these paths unless explicitly requested:
- `remotion/node_modules/`, `remotion/package-lock.json`, `web/node_modules/`, `**/__pycache__/`
- `archive/`, `backups/`, `scratch_qa/`, `projects/`
- `projects/*/.build_tmp/`, `projects/*/output.mp4`, `output.mp4`
- `example_video/`, `assets/`, `tests/remotion-smoke/output.mp4`, `tests/speech-smoke/output.mp4`
- Binary/media files (`.mp4`, `.png`, `.jpg`, `.wav`, `.mp3`, `.ttf`) and large lock/log files.
- Read targeted line ranges (`StartLine`/`EndLine`) instead of whole large files.
