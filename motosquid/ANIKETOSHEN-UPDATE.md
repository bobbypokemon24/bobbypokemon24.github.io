# MotoSquid / AniketosHEN 14.00 update (19 Dec 2026)

## Official source
- Release: https://github.com/MotoSquid/PS5-14.00-Debug-Menu/releases/tag/14.00-aniketoshen-source
- Writeup: https://github.com/MotoSquid/PS5-14.00-Debug-Menu/blob/main/ANIKETOSHEN_14.00.md
- AniketosHEN upstream checkout: `029bca4d67d3f27760f1c92a2c00ea556ff95a26` plus source patch; see BUILD_INFO.md.
- Official release: source-rebuilt AniketosHEN v0.04w on PS5 firmware 14.00 with stock `elfldr-v0.28` loader from `probe757`. Upstream reports three clean reload tests.

## What changed in this mirror
- Added a **separate optional** page at `/motosquid/hen.html`, selecting the existing local `payload.probe757.js` and its existing `probe757_payload.elf` without changing the original `/motosquid/` default (`probe722`).
- No exploit/kernel logic changed. No AniketosHEN ELF binaries copied, automatically transmitted, or executed as part of this website update.
- On-console testing of this optional page has **not** been performed.

## Important integration boundaries
- `probe757` is the upstream TCP 9021 loader entry point, **not** AniketosHEN itself.
- Full AniketosHEN deployment needs the release's source-built `bootstrapper.elf` sent over TCP 9021 from a separate capable client. A static GitHub Pages website cannot send arbitrary TCP sockets, so the web page alone does not install HEN.
- Upstream says HEN startup logs follow `util` -> `daemon` -> `toolbox wait` -> `done`, and successful runtime evidence includes the ShellUI Toolbox/Home overlay and port 9048. Treat these as independent confirmations, not consequences inferred from a PID, `VERDICT`, or round count.
- Upstream cautions that reboot persistence, Linux boot, and testing of some Toolbox functions remain incomplete.
- Download official assets from the tagged upstream release and verify against the release's SHA1SUMS and SHA-256 hashes in the writeup. Do not assume that an older prebuilt-patched ELF and the newly source-rebuilt ELF are interchangeable.

## Implemented dashboard improvements (v2.1)
- Both entry pages now link to one another; the HEN page includes the release link, cautions, and optional loader selection.
- Dashboard distinguishes 90-round probe722 from 144-round probe757 and reads POC_ROUNDS when declared.
- Probe757 evidence summaries no longer interpret P722-only proof markers as HEN outcomes.
- File audit checks the selected probe and its loader ELF; explicit stage markers are no longer automatically treated as errors.
- Copy and text-export reports describe the probe757 browser verification boundary.

## Remaining improvements
1. Build an evidence-based multi-stage diagnostic model for `probe722` (default 90 rounds) and `probe757` (144 rounds). Detect each plan from the actual script and dynamically supplied round count rather than a hard-coded guess.
2. Summarize stages separately: userland started, kernel/write proof, `probe757` loaded, TCP 9021 externally verified, `bootstrapper.elf` delivered, HEN util/daemon/toolbox startup, and on-console Toolbox verified.
3. Classify each stage as confirmed/failed/unknown and explain missing evidence. Never equate `pid=` or `VERDICT` with confirmed HEN operation.
4. Test the shared diagnostics observer in the real PS5 browser, including potential timing and memory interactions with the active exploit, before treating it as console-qualified.
5. Check actual asset paths, versions, hash manifest, and cache invalidation; make reports copyable from iPhone. Preserve the previous working launcher and do not silently switch the default.
6. Test with fixtures first; disclose that physical PS5 Slim 14.00 verification and TCP transmission are not performed here.
