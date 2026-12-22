# Credits

Inkjet / Kraken would not exist without the PS5 homebrew community. Thank you!

## Exploit and research

- **[Andrew-dll](https://github.com/Andrew-dll) (`@Andriushkajs`)** — author of
  the original [galberik-userland](https://github.com/Andrew-dll/galberik-userland)
  WebKit exploit chain that Kraken builds on.
- **[mja00](https://gist.github.com/mja00/f9c4c2d551e1d85cdaff38d8aad3a76e)** —
  public PS5 14.00 stale-GPU-PTE / `PF_ROUTE` KASLR writeup, stability
  suggestions, and JIT direction.
- **[timytookatimber](https://github.com/timytookatimber)** — upstream 14.00
  offset fixes and testing.
- **[5a796d](https://github.com/5a796d)** — upstream 14.10 offsets and testing.
- **MotoSquid** — Kraken/Inkjet launcher, 14.00/14.10 integration, multi-target
  fd-table injection, HEN handoff and this community distribution.

## HEN stack

- **[xS3Cx / AniketosHEN](https://github.com/xS3Cx/AniketosHEN)** —
  **AlexZero** (author/maintainer) and **Andriushka.exe (`negus_fire`)**
  (co-author/maintainer) — the HEN stack ported to 14.00 for Kraken.
  AniketosHEN is built on:
  - [OnionHEN](https://github.com/aydencharles/onionHEN) — 麒麟 / 0xp0co & contributors
  - [etaHEN](https://github.com/LightningMods/etaHEN) — LightningMods
  - [GoldHEN](https://github.com/GoldHEN/GoldHEN) — SiSTR0

## Bundled / related components

- **[EchoStretch / sleirsgoevy](https://github.com/EchoStretch/kstuff-lite)** —
  kstuff-lite (bundled in AniketosHEN)
- **[drakmor](https://github.com/drakmor/ShadowMountPlus)** — ShadowMountPlus
  (bundled in AniketosHEN)
- **[astrelsky](https://github.com/astrelsky/libhijacker)** — libhijacker
  (bundled in AniketosHEN)
- **[buzzer-re](https://github.com/buzzer-re/NineS)** — NineS ShellUI injection
  (bundled in AniketosHEN)
- **[ps5-payload-dev](https://github.com/ps5-payload-dev/elfldr)** — elfldr /
  PS5 Payload SDK (John Törnblom and contributors)

## kstuff-ng no-TF payload (experimental)

- **[EchoStretch / kstuff-ng](https://github.com/EchoStretch/kstuff-ng)** —
  next-generation kstuff built on sleirsgoevy's original kstuff; authors
  **EchoStretch, Drakmor, Pharaoh2k, ArkSama and Fuuko** (GPL-3.0).
- **[mja00 / kstuff-ng `feat/14.00-no-tf`](https://github.com/mja00/kstuff-ng/tree/feat/14.00-no-tf)** —
  no-TF 14.xx startup path, experimental P2 FPKG `verifyImage` hook, and P3
  FSELF lock-poison hooks (`8823d230`, including `bcf43ccd` / `1b4e0d927f`,
  used for the current P3 artifact); the no-TF `SYS_mprotect` core-loading
  widening hook is a local Kraken build change.
- **[thelogicalgate / PS5-TLG-Jailbreak](https://github.com/thelogicalgate/PS5-TLG-Jailbreak)** —
  bundled and distributed the earlier prebuilt P2 `kstuff-ng-14.10-notf-fpkgp2.elf`
  artifact (`ceb9959`).
- **[LNKtwo](https://github.com/LNKtwo)** — independent self-build of `a63e702`
  and retail 14.10 FPKG patch-install verification reported in
  [EchoStretch/kstuff-ng issue #89](https://github.com/EchoStretch/kstuff-ng/issues/89).
- **[drakmor / LibProsperoPKG](https://github.com/drakmor/LibProsperoPKG)** —
  `HomebrewTest` test package source used for the 14.00 FPKG install/launch tests.

## RetroArch PS5 folder build (release asset)

- **[Mihawk / PS5_RetroArch](https://github.com/mihawk-99/PS5_RetroArch)** —
  author of the PS5 RetroArch v4.7.0-beta-4 port, clean-room `libc.prx` shim,
  Lapy and bundled build scripts (GPL-3.0-or-later, © 2026 Mihawk).
- **RetroArch / libretro and all core/asset authors** — upstream RetroArch
  1.22.2 and bundled cores/assets; exact source revisions, licence texts and
  non-commercial terms are in `PPSA99169/licenses/README.txt` inside the
  archive.
- **Kraken** — canonical-NID `libc.prx` hash repair (`f8ef6543…`), folder
  deployment and `mount-retro.elf`, and retail 14.00 validation. Build details
  and caveats: [`artifacts/retroarch/README.md`](artifacts/retroarch/README.md).

## Research archive

Deep exploit notes, calibration data, logs and historical probes:
[**MotoSquid/PS5-14.00-Debug-Menu**](https://github.com/MotoSquid/PS5-14.00-Debug-Menu).
