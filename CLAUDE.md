# HTML Library Manager — Contributor Instructions

## Prerequisites
Works on macOS, Linux, and Windows with Python 3.10+. Runtime requires only the Python standard library (zero third-party dependencies). Browser regression tests use Node.js and an installed Playwright package; set `PLAYWRIGHT_MODULE` to its `index.mjs` and `CHROMIUM_EXECUTABLE` (or `CHROME_HEADLESS_SHELL`) to a headless Chromium binary before running them.

## Project Map
- `library.py`: Read-only local HTML discovery, symlink-safe extraction (`lstat` + `O_NOFOLLOW`), and extractive topic labels.
- `manager.py`: Index state persistence, static/shareable HTML catalog export (`export`, `--shareable`), cross-platform `open_target()`, and optional loopback HTTP server (`serve`) with per-request CSP nonces.
- `editor.py` & `editor.html`: Service-mode visual editor backend and workbench (directory-scoped offline-first preview, versioned saves, unified text diffs, annotations, raster-only uploads, allowlisted-env Codex jobs, auto-pruned job directories).
- `moderation.py`: Fail-closed server-side NSFW/jailbreak text & HTML moderation plus BYOK/custom-endpoint and JSON depth rejection (`422`/`503`).
- `index.html`: Shared UI template for loopback service mode, portable static export, and shareable redacted export (all 10 UI states, CJK IME safety, `<mark>` search highlighting, EN/ZH toggle).
- `docs/PRD.md`, `docs/TECH.md`, `docs/REQUEST.md`: Product scope, trust boundaries, and core requirements.

## Workflow
1. Preserve original HTML files. Scanning and searching never modify source files or execute source HTML scripts.
2. Configure default roots via `HTML_MANAGER_ROOTS` (OS path-separated) or pass `--root <dir>` explicitly. Without custom config, defaults are `Documents`, `Downloads`, and `Desktop`.
3. Run Python unit tests (with bytecode disabled to keep worktrees clean):
   ```sh
   PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v test_library.py test_manager.py test_editor.py test_portable.py
   ```
   Automated tests use temporary directories and a fake `codex` script; never invoke the real Codex CLI from tests.
4. Run Playwright browser suites (320 / 390 / 768 / 1440 viewports, fixtures isolated inside `os.tmpdir()` so the repository worktree stays clean):
   ```sh
   export PLAYWRIGHT_MODULE=/path/to/playwright/index.mjs
   export CHROMIUM_EXECUTABLE=/path/to/chrome-headless-shell
   node test_browser.mjs
   node test_editor_browser.mjs
   node test_mobile.mjs
   ```
   `test_mobile.mjs` reports `WEBKIT UNVERIFIED` if the matching WebKit revision is not installed; set `REQUIRE_WEBKIT=1` to require WebKit.
5. Static export examples:
   ```sh
   python3 manager.py export --root "$HOME/Documents" --out /tmp/catalog.html --force
   python3 manager.py export --root "$HOME/Documents" --out /tmp/shareable.html --shareable --force
   ```
   `--shareable` strips local `path`, `root`, and `file://` URIs for safe external sharing.

## Security & Scope Boundaries
- Never weaken `validate_root()` for HTTP `POST /api/roots`, never weaken `ModerationGate`, never reintroduce `script-src 'unsafe-inline'` or `prompt()`/`confirm()`, and never allow `.svg`/`.html` assets into `Editor.apply()`.
- Keep source deletion, cloud upload, BYOK remote endpoints, and unattended background startup out of scope.
