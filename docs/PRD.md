# HTML Library Manager — Product Requirements

## User and Outcome
Creators, researchers, and developers retrieve local HTML pages using extractive topic labels and full-text search, then open original files immediately across macOS, Linux, and Windows. In optional loopback service mode (`127.0.0.1`), users can also edit pages in place with version backups, diff previews, annotations, and optional moderated local Codex CLI jobs. Scanning and search never modify sources; only an explicit save, restore, or applied Codex job writes, always after creating a version backup.

## Must (<= 7)
1. Discover HTML/HTM within explicit source roots (`Documents`, `Downloads`, `Desktop`, or `HTML_MANAGER_ROOTS` / `--root`), excluding hidden, credential, dependency, cache, and symlink paths. Disclose coverage, skipped/failed files, and bounded scan status.
2. Extract title/headings/body without executing scripts; topic label up to 20 characters, preserve original filename, give evidence snippet and derivation.
3. Search filename/title/label/body with safe `<mark>` DOM highlighting; theme/folder filters, modified/name sorting, and EN/ZH UI toggle.
4. Click open original HTML through an indexed identifier using cross-platform native handlers (`open` / `xdg-open` / `os.startfile`), preserving original relative assets; stale or symlink-swapped sources return actionable errors.
5. Refresh additions/changes/removals without editing sources; persistent favorites/recent history with all 10 UI states (empty, loading, populated, partial, error, disabled, offline, permission_denied, large_data, interrupted).
6. Responsive, keyboard-accessible UI with full CJK IME safety at 320/390/768/1440 viewports; per-request CSP nonces (`'nonce-...'`), zero `unsafe-inline` script execution, zero untrusted markup injection, and zero external UI assets.
7. Portable offline static catalog (`export`) and redacted `--shareable` mode stripping local `path`/`root`/`file://` URIs.

## Editing (Service Mode Only)
E1. Edit text and inline formatting in place; accessible `<dialog>` modals for links (strictly allowing `https:`, `http:`, `mailto:`, `#`, or relative paths) and confirmations; element styles, move/duplicate/delete/hide, HTML fragment edit; image alt and local raster image replacement (`png`/`jpeg`/`gif`/`webp`, magic-byte verified) into `<stem>_assets/`.
E2. Save with version backup, atomic write (`lstat` + `O_NOFOLLOW`), base-digest conflict refusal (`409`), and single-file reindex; version list with unified text diff preview before restore.
E3. Annotations stored outside the page (`text`/`layout`/`image`/`other`; `open`/`sent`/`done`), with `beforeunload` protection covering `dirty || uploading > 0 || saving || pendingNoteSave`.
E4. Codex jobs: fail-closed server-side NSFW & BYOK/depth moderation gate (`moderation.py`) on input and output; scrubbed allowlisted environment; isolated copy; `codex exec` workspace-write; strict magic-byte raster-only asset apply (rejecting `.svg`, `.html`, `.htm`, and mismatched magic bytes); auto-pruned expired job directories; logs/diff/cancel/one-click undo; restart marks running jobs `interrupted`.
E5. Page scripts never run in the editor (sandboxed iframe without `allow-scripts` + offline-first `PREVIEW_CSP` `script-src 'none'; frame-src 'none'; object-src 'none'`); preview scoped strictly to `Path(record['path']).parent`; editor markup never saved.

## Won't
Source delete/rename/move, cloud upload, BYOK/custom remote endpoints, executing page scripts in the manager, unattended login startup, automatic volume mounting, unbounded whole-disk crawl.
