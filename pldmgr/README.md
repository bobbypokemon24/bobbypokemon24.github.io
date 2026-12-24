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
