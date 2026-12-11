# clients/desktop/ — Electron And Windows Distribution

Applies on top of the [root guide](../../AGENTS.md) and
[shared renderer guide](../ui/AGENTS.md).

- `src/main/` owns app windows, update checks, native capture, and API access
  through the existing Electron session. `src/preload/` exposes a narrow IPC
  interface. Keep privileged operations out of the renderer and preserve
  context isolation; do not add broad Node or IPC access.
- `src/renderer/` owns desktop routing, overlay/window UX, and adapters to
  `@calc-translation/ui`. Leave system audio, pinning, boot behavior, and
  update-channel controls desktop-specific. Do not log credentials, tokens,
  or full production request URLs.
- From the repo root, use Node 24 with npm 11 and run
  `npm ci --workspace=clients/desktop --workspace=clients/ui`.
  `npm run dev:desktop` starts Electron. `npm run build:desktop` builds all
  Electron entry points. `npm run package:desktop` builds the Windows NSIS
  installer without publishing.
- Source and release automation now live here. Keep the existing `appId`,
  installer options, and GitHub Releases feed (`jcarpenter-uam/calc-translation-desktop`)
  so installed clients can still update. Do not replace or archive the feed
  without a tested installed-client migration.
- For a release, bump the desktop package version and regenerate the root
  lockfile. Run the [Desktop release workflow](../../.github/workflows/desktop-release.yml)
  with `publish` off first. Check the installer, blockmap, and `latest.yml`.
  The GitHub provider uses `latest.yml` on both channels; beta releases are
  marked as GitHub prereleases, and the beta updater can fall back to this
  manifest. Before publishing, configure required reviewers
  and allowed branches on the `desktop-release` GitHub environment. Set its
  `DESKTOP_RELEASE_TOKEN` to a token with release write access limited to the
  feed repository. Never commit the token.
- On Windows, verify upgrading an installed copy, overlay handoff, microphone
  and system-audio capture, download, and switching beta back to stable as
  applicable. A Linux cross-build is not a substitute for these runtime checks.
