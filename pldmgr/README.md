# Kraken PS5 14.00: custom PLDmgr catalog

Catalog URL (copy into Payload Manager Settings -> Manage Sources -> Add Source):

https://bobbypokemon24.github.io/pldmgr/payloads.json

This uses the exact object-wrapper `name` + `payloads` format in [PLDmgr's custom repository specification](https://github.com/itsPLK/ps5-payload-manager/blob/main/CUSTOM_REPOSITORIES.md).

## Content and safety

- kstuff-ng P3, **14.00 only**. Kernel patch: once per boot.
- AniketosHEN 2.1 bootstrapper, **14.00 only**. Requires kstuff; avoid duplicate injection.
- ShadowMountPlus 1.7beta13, retail 14.00 fallback build. Do not launch if the service is already live (for example, the web UI responds on port 10101).

Every entry includes an upstream source and SHA-256 digest. All links are publicly hosted; PLDmgr checks SHA-256 on download. No firmware 14.23 payloads are included. Payloads are **manual use only**; do not turn on autoload for kstuff/HEN when another launcher already loads them.

The AniketosHEN entry uses the already-deployed, user-tested `kraken/bootstrapper.elf`; the other binaries come from pinned upstream commits. Integrity hashes are based on the upstream verification files. This repository does not replace an existing jailbreak and does not prove a particular ELF is compatible with your live session.

## Add to PLDmgr

1. Load PLDmgr v0.6.6 with your existing ELF loader, if it is not already running.
2. Open `http://<your-PS5-IP>:8084/` on your phone.
3. Navigate to **Settings -> Manage Sources -> Add Source**.
4. Paste the catalog URL shown above and add it.
5. Check that the source appears as **Kraken PS5 14.00 - Curated Payloads**.
6. Download only what is needed and refrain from running anything already active.

Source syntax and safety documentation: https://github.com/itsPLK/ps5-payload-manager/blob/main/CUSTOM_REPOSITORIES.md

For maintenance, edit `pldmgr/payloads.json`. Keep URLs pinned, update SHA-256 for any new binary, and never silently substitute a 14.23 ELF into the 14.00 catalog.

## Additional utilities (added December 23, 2026)

| Payload | Intended use | Firmware qualification |
|---|---|---|
| ftpsrv v0.23 | PS5 file-transfer server, port 2121 | General PS5 build; 14.00 not specifically tested; skip if HEN FTP is active |
| BFpilot v0.5.1 | Browser-based file manager | Author-tested on 11.6; **14.00 unverified** |
| Cooling & System Center v2.17.1 | Diagnostics, sensors, storage and cooling dashboard | Author documents SDK support for 1.00–14.40, but hardware-tested on 12.00 |
| ps5-hwinfo 0.1 | Read-only telemetry to ELF loader output | General PS5 build; **14.00 unverified** |
| klogsrv v0.9 | Kernel log stream on port 3232 | General PS5 build; **14.00 unverified** |

The extra utilities are downloadable, checksum-verified *candidates*; a manifest hash does not prove firmware compatibility. They have deliberately separate compatibility categories. Start with non-destructive diagnostics; don't enable autoload for firmware-unverified utilities or replace the HEN's existing FTP service.

**Avoid parallel mount daemons** (Kraken Mount vs ShadowMount+) and do not re-run kstuff/HEN or ShadowMount+ when already loaded. Read the upstream README before using functions that alter mounts, fan speed or filesystem permissions.

Download failures can be caused by custom jailbreak DNS blocking GitHub. Switch to working standard DNS after starting the jailbreak if the console can no longer reach its hosting domains.
