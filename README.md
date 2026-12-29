# HTML Library Manager (HTML 资料库管理器)

Cross-platform, zero-dependency local HTML search library, offline catalog exporter, and safe visual editing workbench for creators, researchers, and developers. Built with Python 3.10+ standard library only — no third-party packages, no telemetry, and no cloud uploads.

在 macOS、Linux、Windows 上离线检索本机 HTML 资料、按主题浏览并一键打开原文件。运行时仅依赖 Python 3.10+ 标准库；扫描与搜索不修改原 HTML、不执行页面脚本；编辑器写入前自动备份并支持文本 Diff 对比。

## Quick Start / 首次试用

Run an isolated demo inside a temporary folder (does not scan your personal folders or touch your default state directory):

```sh
demo="$(mktemp -d)"
mkdir -p "$demo/sources"
printf '%s\n' '<!doctype html><meta charset="utf-8"><title>Sample Report</title><p>Offline full-text search demo</p>' > "$demo/sources/example.html"

# 1) Export a self-contained offline catalog (add --shareable to strip local paths and file:// URIs)
python3 manager.py export --root "$demo/sources" --state-dir "$demo/state" --out "$demo/catalog.html"
python3 manager.py export --root "$demo/sources" --state-dir "$demo/state" --out "$demo/shareable.html" --shareable

# 2) Or start the optional loopback manager + visual editor (127.0.0.1 only)
python3 manager.py serve --root "$demo/sources" --state-dir "$demo/state" --port 0
```

You can also install the CLI entry point locally via `pyproject.toml`:

```sh
pip install --no-build-isolation .
html-library-manager --help
```

## Key Features / 核心能力

- **Cross-platform Neutral Defaults**: Scans `Documents`, `Downloads`, and `Desktop` by default, or any custom list via `HTML_MANAGER_ROOTS` (path-separated) / `--root` / in-app settings. Opens original files natively via `open` (macOS), `xdg-open` (Linux), or `os.startfile` (Windows).
- **Traceable Extractive Labels & Safe Search Highlighting**: Derives concise topic labels (`<= 20` chars) from `<title>` -> `<h1>`–`<h3>` -> filename without executing scripts. Full-text and metadata-only search highlight matches safely via DOM `<mark>` nodes (zero `innerHTML`), with EN/ZH language toggle and full CJK IME safety.
- **Portable & `--shareable` Static Exports**: Export a single self-contained HTML catalog with Web Worker / chunked offline full-text search plus no-JS fallback text index. Use `--shareable` to redact local `path`, `root`, and `file://` URIs before sharing.
- **Script-Free Visual Editing Workbench (`/edit?id=...`)**:
  - Direct text formatting (accessible `<dialog>` link modal allowing only `https:`, `http:`, `mailto:`, `#`, or relative paths), element inspector/reordering, and magic-byte-verified raster image uploads (`PNG`/`JPEG`/`GIF`/`WebP`) into `<stem>_assets/`.
  - Automatic version backups (up to 60 per page) with unified text **Diff preview** before restoring versions or undoing Codex edits, plus base-digest `409` conflict protection.
  - External annotations and optional isolated local `codex exec` jobs (`workspace-write` sandbox) with allowlisted environment scrubbing, strict raster-only asset verification (rejecting `.svg`/`.html`/mismatched headers), auto-pruned temp directories, and fail-closed server-side NSFW & BYOK moderation (`moderation.py`).
- **Hardened Local Security**:
  - Loopback-only (`127.0.0.1`), per-run CSRF token, exact `Host`/`Origin`/`Sec-Fetch-Site` enforcement, strict `application/json` Content-Type checking, RFC 8259 JSON parsing (`allow_nan=False` & rejecting `NaN`/`Infinity`).
  - Per-request cryptographic CSP nonces (`script-src 'nonce-...'`, no `'unsafe-inline'` scripts) on app and editor routes; offline-first `PREVIEW_CSP` (`script-src 'none'; frame-src 'none'; object-src 'none'`) scoped strictly to the edited page's parent directory; symlink TOCTOU protection (`lstat` + `O_NOFOLLOW`).
  - Complete 10/10 UI states (`empty`, `loading` skeleton + `AbortController`, `populated`, `partial`, `error`, `disabled`, `offline` banner + bounded exponential backoff, `permission_denied` `403`/`EACCES` recovery card, `large_data` pagination, `interrupted` `beforeunload` protection) with zero horizontal overflow at `320px`, `390px`, `768px`, and `1440px`.

## Configuration & Launch Helpers / 配置与快捷脚本

- `HTML_MANAGER_ROOTS`: OS path-separated (`:` on macOS/Linux, `;` on Windows) default source roots.
- `HTML_MANAGER_CODEX`: Optional explicit path to the local `codex` CLI binary.
- `启动本机管理器.command` & `更新静态目录.command`: Optional macOS double-click helpers (`HTML_MANAGER_EXPORT_ROOT` / `HTML_MANAGER_EXPORT_OUT` override defaults).
- `mobile-shortcuts/`: Optional read-only Apple Shortcuts builder (`build.py`) and setup guide (`手机试用指导.md`).

## Testing / 测试与验证

Python unit tests (zero external dependencies, isolated temporary directories, fake Codex):

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v test_library.py test_manager.py test_editor.py test_portable.py
```

Playwright multi-viewport browser regression suites (`320`, `390`, `768`, `1440` viewports; fixtures created in `os.tmpdir()`):

```sh
export PLAYWRIGHT_MODULE=/path/to/playwright/index.mjs
export CHROMIUM_EXECUTABLE=/path/to/chrome-headless-shell
node test_browser.mjs
node test_editor_browser.mjs
node test_mobile.mjs
```

## Project Layout / 目录结构

| Path | Role |
| --- | --- |
| [`library.py`](library.py) | Read-only HTML discovery, symlink-safe extraction, and topic labels |
| [`manager.py`](manager.py) | Catalog state, cross-platform `open_target()`, static/shareable export, and loopback HTTP server |
| [`editor.py`](editor.py), [`editor.html`](editor.html) | Visual editor backend and workbench (directory-scoped preview, diffs, versions, annotations, Codex jobs) |
| [`moderation.py`](moderation.py) | Fail-closed server-side NSFW/jailbreak moderation and BYOK/depth payload guard |
| [`index.html`](index.html) | Shared frontend template for service, portable, and shareable modes |
| [`pyproject.toml`](pyproject.toml) | Zero-dependency package metadata and `html-library-manager` CLI entry point |
| [`mobile-shortcuts/`](mobile-shortcuts/) | Optional Apple Shortcuts read-only index generator and guide |
| [`docs/`](docs/) | [`PRD.md`](docs/PRD.md), [`TECH.md`](docs/TECH.md), [`REQUEST.md`](docs/REQUEST.md) |
| `test_*.py`, `test_*.mjs` | Unit tests and Playwright browser regression suites |

## Pro Kit & Contact / 创作者进阶与联系

HTML Library Manager is 100% open-source under the MIT License and works completely offline. For curated HTML report templates, creator publishing workflows, and pure-digital companion packs, visit the Z-Turns / Waffo Pro Kit at [zturnsgo.com](https://zturnsgo.com) or reach out via [tony@zturnsgo.com](mailto:tony@zturnsgo.com).

## License

Released under the [MIT License](LICENSE).
