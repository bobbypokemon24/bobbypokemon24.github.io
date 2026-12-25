# Kraken 2.0 (independent GitHub Pages companion)

URL: https://bobbypokemon24.github.io/kraken2.0/

The original `/kraken/` launcher is left intact.

## Implemented

- Isolated Kraken 2.0 launcher page, sharing the existing tested exploit assets under `/kraken/`.
- Mobile searchable catalog with firmware 14.00-specific MotoSquid downloads.
- Remembered PS5 IPv4 address and one-tap links to HEN :5055, PLDmgr :8084, Orbit :34177, ShadowMount+ :10101, and Kraken Mount :8097.
- Optional explicit handoff to the PS5's ELF loader on :9021 **only for selected ELF service tools**, with a confirmation dialog. This depends on a compatible ELF loader actually running on the console; it is not proof of payload success.
- A guided workflow for FFPKG/ZIP app installs using already available HEN Files/FTP, with a prominent distinction between ELF payloads and app images.
- A manual GitHub releases metadata check that compares the site's pinned v1.1.0 catalog with the latest published Kraken release. It does **not** inspect installed PS5 versions or auto-update files.

## Actual limitations

GitHub Pages cannot execute MotoSquid's `host.py`, provide its `/packages/install`, `/packages/remove`, `/packages/updates`, `/payloads/run`, or `/payloads/save` endpoints, inspect the PS5 file system, or silently read services that block cross-origin requests. PLDmgr's `/api/v1/launch` and `/api/v1/update` POST endpoints deliberately reject cross-site Origin/Referer headers. Do not attempt to bypass that protection.

The Kraken site can open the actual HEN/PLDmgr web interfaces, but a direct hyperlink does not start the service. Upstream's package lifecycle automation requires a device-side backend or the Python host. The static companion cannot replace it.

## Safety and verification

- PS5 14.00 is the targeted firmware for the patched assets. 14.10 packages are not established as tested.
- Don't load kstuff/HEN twice per boot or re-inject a service already running.
- Check console status and logs after every action. No hardware launch or installation has been confirmed by this site itself.
- Upstream warns of serious crashes/Safe Mode risks. Preserve save backups.
- GitHub files have been committed and checked, but iPhone Safari and physical PS5 hardware behavior have not been verified.
