# Architecture and Trust Boundaries

## Shared Index (`library.py`)
`library.py` performs read-only local HTML discovery and metadata extraction without executing scripts or following symlinks (`lstat()` + `O_NOFOLLOW` + `fstat()` regular-file verification). Topic labels are extractive (`<title>` -> `<h1>`–`<h3>` -> filename), not AI-generated claims. The UI renders all untrusted fields strictly via `textContent` / safe DOM nodes (`<mark>`).

## Delivery Modes (`manager.py`)
- **Static offline catalog (`export`)**: Self-contained HTML file with embedded JSON metadata and optional `file://` links.
- **Shareable redacted catalog (`export --shareable`)**: Strips absolute `path`, `root`, and `file://` `uri` fields, redacts `report.roots`/`issues`, and clears `ignored_paths`.
- **Optional loopback runtime (`serve`)**: Python standard library `ThreadingHTTPServer` bound strictly to `127.0.0.1` with random per-run CSRF token (`X-HTML-Token`), exact `Host`/`Origin` and `Sec-Fetch-Site` checks, strict Content-Type matching (`/^application\/json(?:\s*;|$)/i`), strict RFC 8259 JSON parsing (`parse_constant` rejecting `NaN`/`Infinity`) and serialization (`allow_nan=False`), per-request cryptographic CSP nonces (`'nonce-...'`, no `script-src 'unsafe-inline'`), bounded POST sizes, indexed IDs only, and cross-platform native open (`open` / `xdg-open` / `os.startfile`).

## Editor Sandbox & Preview Confinement (`editor.py`, `editor.html`)
- `/p/<id>/<relative>` holds `catalog.lock` during record lookup and scopes resolution strictly to `Path(record['path']).parent` (never the entire source root). Lexical path checks via `allowed_path()` precede resolution, and reads use `lstat()` + `O_NOFOLLOW` + `fstat()` regular-file verification.
- HTML previews are served with offline-first CSP: `default-src 'self' data: blob:; script-src 'none'; frame-src 'none'; object-src 'none'; connect-src 'none'; form-action 'none'; base-uri 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'self'`.
- `editor.html` embeds previews inside `<iframe sandbox="allow-same-origin">` (without `allow-scripts`), validates link URLs to strictly allow `https:`, `http:`, `mailto:`, `#`, or relative paths (rejecting `javascript:`, `data:`, `vbscript:`), uses accessible `<dialog>` modals with unified text diff previews, and pauses job polling with bounded exponential backoff when offline or unreachable.
- Writes follow: backup (`0600` atomic write) -> `lstat` + `O_NOFOLLOW` digest re-check -> atomic rename -> single-file reindex. Base SHA-256 mismatch returns `409`.

## Content Safety & Codex Isolation (`moderation.py`, `editor.py`)
- `ModerationGate` enforces fail-closed input and output checks on `/api/editor/codex`, `/api/editor/upload`, and all POST payloads:
  - Rejects BYOK / custom-endpoint keys (`apiKey`, `baseUrl`, `proxyUrl`, `customUrl`, `endpoint`, etc.) and JSON nesting depth > 10 with HTTP `422`.
  - Runs NFKD normalization -> strip `Cf`/`Mn`/`Me` -> Traditional-to-Simplified CJK & Cyrillic/Greek homoglyph folding -> punctuation-stripped pass BEFORE leet -> leet pass -> CJK ASCII-bridging pass. Any violation returns HTTP `422`; unexpected moderation errors fail closed with HTTP `503` and never write to disk.
- Codex jobs run `codex exec -s workspace-write -c approval_policy="never"` in a private (`0700`) `state/editor/jobs/<id>/work` directory with an explicitly allowlisted environment (scrubbing `*KEY*`, `*SECRET*`, `*TOKEN*`, `*PASS*`, `*AUTH*`).
- `Editor.apply()` moderates Codex output HTML/summary/asset names and allows ONLY magic-byte-verified raster images (`PNG`/`JPEG`/`GIF`/`WebP`) matching their file extensions (explicitly rejecting `.svg`, `.html`, `.htm`, hidden files, symlinks, or mismatched headers) before writing anything to disk.
- Expired job directories under `state/editor/jobs/` are automatically pruned on startup and job completion.

## Source & Scan Limits
Default roots are `Documents`, `Downloads`, and `Desktop`, overridable via `HTML_MANAGER_ROOTS` (path-separated) or `--root` / `config.json`. Nested explicit roots automatically receive independent scan budgets. Hidden, sensitive, symlink, dependency, build, and cache directories are skipped. Caps: 4 MiB / 100k chars per file, 50k entries per root, 60s / 150k entries / 12k pages / 40M chars global. Partial scans preserve unvisited records flagged `stale`.
