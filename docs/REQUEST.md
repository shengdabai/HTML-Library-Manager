# Product Origin & Core Requirements

## Problem Statement
Creators, researchers, and developers accumulate hundreds of standalone local HTML files (reports, exported notes, prototypes, tutorials) across multiple folders. Standard OS file search rarely exposes concise page topics, struggles with script-noisy HTML markup, and lacks a safe way to annotate or revise pages without risking accidental overwrites.

## Core Goals
1. **Safe Read-Only Discovery**: Scan explicitly configured local directories (`Documents`, `Downloads`, `Desktop`, or custom roots via `HTML_MANAGER_ROOTS` / `--root`) while excluding hidden, credential, symlink, dependency, build, and cache directories.
2. **Traceable Extractive Labels**: Extract concise topic labels (<= 20 chars) from `<title>`, headings (`<h1>`–`<h3>`), or filename without executing any HTML scripts or sending content to remote APIs.
3. **Instant Search & Native Open**: Provide full-text and metadata-only search, theme-folder grouping, favorites, recent history, and cross-platform native open (`open` on macOS, `xdg-open` on Linux, `os.startfile` on Windows).
4. **Portable & Shareable Exports**: Generate self-contained offline HTML catalogs (`export`), plus a redacted `--shareable` mode that strips local absolute paths and `file://` URIs.
5. **Safe In-Place Editing Workbench**: In loopback service mode (`127.0.0.1`), allow script-free visual text/element editing, versioned backups with text diff preview, external annotations, and optional moderated local Codex CLI jobs with strict raster-image and NSFW/BYOK guardrails.

## Non-Goals
- Unbounded whole-disk crawling or silent background daemons.
- Source file deletion, cloud upload, user accounts, or payment gateways.
- Executing untrusted source HTML scripts inside the manager or editor preview.
