# PS5 Control Center

A $0 **post-jailbreak** dashboard for PS5 14.00, intended for use after AniketosHEN is running.

## Use from Android Chrome

In Termux, enter these commands:

    pkg install python curl -y
    mkdir -p ~/ps5-control
    cd ~/ps5-control
    curl -fL -o index.html https://raw.githubusercontent.com/bobbypokemon24/bobbypokemon24.github.io/main/ps5-control/index.html
    curl -fL -o bridge.py https://raw.githubusercontent.com/bobbypokemon24/bobbypokemon24.github.io/main/ps5-control/bridge.py
    python bridge.py

Open **http://127.0.0.1:8765** on the same Android phone.

## From the PS5 browser

If your PS5 browser can open arbitrary LAN URLs, run on Android:

    python bridge.py --bind 0.0.0.0

Then open http://ANDROID-LAN-IP:8765 in your PS5 browser.

**Security:** LAN bridge has NO password. Only use on a trusted private Wi-Fi network and do not expose to the internet. It supports *read-only* status endpoints. Stop the Termux process to shut it down.

## GitHub Pages preview

https://bobbypokemon24.github.io/ps5-control/

GitHub Pages uses HTTPS; mixed-content rules and CORS may block fetches from HEN/ShadowMountPlus/Orbit Store local HTTP servers. Direct links to the services still open separately. Use the Termux bridge for reliable monitoring.

## Features shipped in v0.1

- HEN status check and direct HEN UI link.
- Orbit Store version/registration error check and direct service link.
- ShadowMountPlus service link and best-effort health endpoint probe (not guaranteed to exist on the installed build).
- Post-jailbreak checklist, copyable diagnostics, and firmware 14.00 version warning.
- All service actions read-only. **No installation, package changes, auto-updates, or payload starts**.

## Future development

Verify exact ShadowMountPlus endpoints, add library scan reporting, and later add user-approved authenticated operations. Hardware testing remains outstanding. Avoid upgrading away from the MotoSquid-patched AniketosHEN 2.1 solely because an upstream update is advertised.

## One-tap smart check (v0.2)

Uses read-only HEN health, HEN payload inventory, Orbit Store state and best-effort ShadowMountPlus health. Running payloads are detected and skipped. It provides the shortest next-step checklist and direct links for missing components. No payloads are launched, settings changed, or packages installed by the dashboard. Protected actions continue inside official interfaces with their built-in approvals.

HEN can require authorization for its payload inventory, in which case the dashboard reports that status as unknown rather than assuming the payload is absent. GitHub Pages may block local HTTP fetches; use the Termux bridge for detection. This version has not been hardware-tested on a console.

## v0.3 diagnostic expansion

One-tap smart check now also inspects the HEN-accessible kstuff P3 log for a reported FPKG patch success, ShadowMountPlus v2 config for `[library] install_all=on`, ShadowMountPlus debug log for SceShellCore launch/sandbox/install hook markers, and the exact Orbit Store `PPSA99177.ffpkg` image in `/data/homebrew` (or `/data/Homebrew`). The local bridge allows only three named log/config files and these two directory paths via GET; arbitrary file reads and writes are denied.

All statuses are evidence-based, not proof of live hook integrity; unavailable/denied endpoints show *unverified*, not missing. The one-tap action is still diagnostics + a duplicate-safe plan, NOT unattended installation. HEN file APIs may require active authorization and may block the Termux bridge. Testing against the user's real console is outstanding.

## v0.4: Actual post-jailbreak action

Corrected ShadowMountPlus 1.7beta13 API integration: status/list routes use POST with JSON, not GET. The dashboard now probes /api/v1/version, /api/v1/settings, /api/v1/images and /api/v1/games, and recognizes PPSA99177 in the ShadowMountPlus catalog.

Added a **Rescan homebrew library** action. Only available from the local bridge bound to **127.0.0.1**, after a successful ShadowMountPlus API v1 probe. Requires a user click and a confirmation dialog; sends a single documented /api/v1/scan request with reset_attempts=false. Throttled to at most once per 30 seconds per bridge process; does not reset attempts, restart payloads, update firmware or install packages. Action writes are disabled in LAN mode (--bind 0.0.0.0). Other API requests remain read-only.

**Important:** Updating GitHub source alone does not update a previously downloaded Termux bridge. Download fresh index.html and bridge.py as described above and restart the local bridge. GitHub Pages may still be blocked from local HTTP APIs. This release is code-reviewed and JavaScript-syntax checked, not tested on a live PS5.

## v0.5 — smart Orbit registration repair

Added a confirmed repair action to the localhost-only Android bridge. It reads ShadowMountPlus v1 capabilities, registered game inventory, and scanned image inventory. If Orbit Store PPSA99177 is already registered, it does nothing; if a single recognized /data/homebrew/PPSA99177.ffpkg (or /data/Homebrew/PPSA99177.ffpkg) source is seen and the title is missing, the action idempotently adds that exact source via `/api/v1/manual/add`, then requests one `/api/v1/scan` with `reset_attempts=false`. If status is unknown, it refuses to write. It does not download, overwrite, uninstall, restart payloads, or update firmware.

The UI presents **Repair Orbit Store registration** separately from **Rescan homebrew library**, each requiring its own user confirmation. The bridge enforces local `127.0.0.1` access, same-origin requests, allowlisted endpoints, and throttling. LAN-binding mode remains read-only. A new GitHub Actions workflow runs Python safety tests and JavaScript syntax validation. These tests use mocked API responses; actual hardware testing is still required. Don't run repair until the real console inventory and registration state are confirmed.
