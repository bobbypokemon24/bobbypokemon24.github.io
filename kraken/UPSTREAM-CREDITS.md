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
  no-TF 14.xx startup path and experimental P2 FPKG `verifyImage` hook
  (commit `ceb9959` used for the bundled artifact).
- **[thelogicalgate / PS5-TLG-Jailbreak](https://github.com/thelogicalgate/PS5-TLG-Jailbreak)** —
  bundled and distributed the prebuilt `kstuff-ng-14.10-notf-fpkgp2.elf`
  artifact; Kraken redistributes the unmodified ELF with its GPL-3.0 license.
- **[LNKtwo](https://github.com/LNKtwo)** — independent self-build of `a63e702`
  and retail 14.10 verification reported in
  [EchoStretch/kstuff-ng issue #89](https://github.com/EchoStretch/kstuff-ng/issues/89).
- **[drakmor / LibProsperoPKG](https://github.com/drakmor/LibProsperoPKG)** —
  `HomebrewTest.pkg` test package used for the 14.00 FPKG install/launch tests.

## Research archive

Deep exploit notes, calibration data, logs and historical probes:
[**MotoSquid/PS5-14.00-Debug-Menu**](https://github.com/MotoSquid/PS5-14.00-Debug-Menu).
