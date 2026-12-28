# Changelog

## 1.3.1 — 2026-12-28

Renders are byte-identical to 1.3.0.

- Large pictures no longer fail with a bare `500` when the screenshot or the page load takes
  longer than 30 s (Playwright's own limit): the render's limit, `RENDER_TIMEOUT_S`, applies, and
  a render that exceeds it gets `504 {"error":"timeout"}` and its browser is replaced.
- `zoom` runs in a worker thread, one picture at a time: the server keeps answering other
  requests while a large picture is enlarged.

## 1.3.0 — 2026-12-18

Chromium and `/glyphs` renders are byte-identical to 1.2.0.

- **Removed: WebKit** (incompatible for clients that used it). `browser=webkit` answers `400`,
  it is gone from `/info`, the web admin and the client's `--browser` / `--install-browser`;
  `font-render-batch` renders with Chromium and Firefox by default. No browser on Windows
  renders like Playwright's WebKit port, and it draws every location of a variable font with the
  default outlines. An installed WebKit stays in `APP\browsers` (`webkit-*`) and can be deleted.
- `font-render FONTS... --instances SEL`: one PNG per instance of variable fonts, several fonts
  as the rows of each picture. `SEL`: `all`, numbers, names or locations
  (`1-6;Condensed Bold;wdth=85,wght=350`); `--list-instances` prints them. Needs fontTools:
  `font-render-client[vf]`. See client/README.md#variable-fonts.
- The client waits and retries when the server is busy (`429`).
- Documented: a variable font's own hints (glyph programs, `cvar`) are applied at the requested
  location (docs/api.md#variable-fonts).

## 1.2.0 — 2026-10-31

API 4 (`/info` `"api": 4`); renders without the new fields are byte-identical to 1.1.0.

- `POST /render` `features`: OpenType features for the text rows as CSS
  `font-feature-settings` (`"kern" 1, "liga" 0, "ss01"`); empty = browser defaults.
  `/info` `render.features`.
- `POST /glyphs` `layout=run` `advances` / `offsets` (font units, as from HarfBuzz): draws a
  shaped run the way an application does — the engine's hinted advance plus the shaper's
  adjustment; GDI through `lpDx` / `ETO_PDY` in whole pixels, DirectWrite through
  `glyphAdvances` / `glyphOffsets` (whole pixels in GDI measuring modes; for a variable font the
  adjustment is taken against the advance at the axis location). `glyphs[].x0` / `y0` are the
  origins drawn. `/info` `glyphs.run_positions`. See docs/api.md#shaped-runs.

## 1.1.0 — 2026-10-26

- Default port 41800 instead of 8000 (8000 is a common development port; 41800 is below the
  range where Windows and Hyper-V reserve ports). Existing installs keep their port on update
  and repair (a checkout imported with `--import-from` stays on 8000 unless its `.env` says
  otherwise); move one with `install.ps1 -Port 41800`. Client defaults follow.
- Web admin login: a Client field (the username for password managers; it must match the
  token, empty = any), so Chrome saves and fills the admin token.
- Embedded mode (`font-render-server embedded`): a private server for a desktop app on
  127.0.0.1, token in memory, handshake on stdout, exits with its parent (docs/embedded.md).
- `font-render-server` on PyPI (a wheel, for embedded mode in hintbench). Playwright is pinned
  exactly (1.58.0), so a package install renders with the tested Chromium; a package install
  keeps its data in the user's folder (`%LOCALAPPDATA%\FontRender`), not in the venv.

## 1.0.2 — 2026-10-19

- The install summary, the server's console and web admin → Overview list the addresses
  clients can use: the computer name (keeps working under DHCP), `<name>.local`, and the
  current IP of each network adapter. How to find the server and fix its IP:
  docs/deployment.md#finding-the-server.
- Port: a repair keeps the installed port (it used to reset it to 8000); if 8000 is taken by
  another program the installer takes the next free port and says which program has it; an
  explicit `-Port` that is taken stops the install before any change, and a refused repair
  restarts the service it stopped.
- Documentation checked against the code: `.env.example` no longer sets a placeholder
  legacy admin token, the checkout install bootstraps with `reset-admin`, examples use
  neutral server names, THIRD_PARTY.md lists what a release brings along.

## 1.0.1 — 2026-10-19

- `install.ps1` run with `irm | iex` no longer closes the PowerShell window when it finishes
  (the summary with the admin token stayed invisible) or fails; started from a
  non-administrator PowerShell it now relaunches itself elevated correctly.

## 1.0.0 — 2026-10-19

First public release.

- One-command install on Windows (`install.ps1`): service, firewall rule, first admin token,
  Start menu, Apps & features entry; repair by running it again; clean uninstall.
- Updates from the web admin: signed releases (Ed25519), stable / beta channels, rollback,
  automatic revert of a version that fails to start.
- `reset-admin` for a lost admin token; audit log.
- Developer mode: local-only switch-on, expiring, deploys of a commit or a working tree.
- `font-render-client` package on PyPI with `font-render login`.
- Rendering: `/render` (Chromium, DirectWrite), `/glyphs` (GDI, DirectWrite), font cache,
  per-client tokens, web admin with load and traffic statistics.
