# HEN-only on PS5 14.00 — iPhone + iSH ($0)

**This is a separate companion payload sender, not an exploit or a feature that an ordinary GitHub Pages webpage can run.** Kraken's native ELF loader uses **raw TCP port 9021**. Browser JavaScript cannot directly write raw TCP bytes. The iPhone must connect to the same local network as the PS5.

## Prerequisites

- PS5 Slim or other retail PS5 on **firmware 14.00**, already jailbroken in **this boot**, with Kraken's ELF loader listening on TCP **9021**. ★Debug Settings alone does not guarantee that the ELF loader is present.
- iPhone and PS5 on same private Wi-Fi network, no guest-network client isolation or blocking.
- Free **iSH** Linux shell for iOS installed from App Store, Python 3 in iSH.
- Back up important saves first. Upstream marks 14.00 HEN/kstuff experimental. It can crash or cause Safe Mode/data loss.

## Instructions

1. On the PS5, find its IP address under **Settings → Network → Connection Status** (for example `192.168.1.55`). Keep the console powered on.
2. On iPhone, open **iSH** and enter:

   ```sh
   apk update
   apk add python3
   wget -O iphone_hen_sender.py https://raw.githubusercontent.com/bobbypokemon24/bobbypokemon24.github.io/main/kraken/iphone_hen_sender.py
   python3 iphone_hen_sender.py 192.168.1.55
   ```

   Replace `192.168.1.55` with the PS5's actual local IP.

3. The script checks the PS5 for an existing HEN session (ports 5055/9048), then checks for Kraken's ELF loader on port 9021. If either is missing/unreachable, it **does not** pretend to have injected HEN.
4. **Before confirming SEND**, leave the browser/User's Guide and go to the PS5 **Home** screen. This avoids known ShellUI instability from injecting HEN while User's Guide remains open.
5. Return to iSH on the iPhone and type `SEND` when prompted. The script verifies the upstream P3 kstuff ELF and AniketosHEN 2.1 bootstrapper against pinned sizes and SHA-256 hashes. It sends **kstuff then HEN** as raw TCP, like upstream `host.py`.
6. Check PS5 Home for the AniketosHEN Toolbox/overlay. A successful TCP transmission alone does **not** prove HEN booted.

If kstuff is already installed **during the current boot**, run `python3 iphone_hen_sender.py 192.168.1.55 --hen-only` to skip sending it again. Do not select that option unless certain kstuff is already active.

## What this does not do

- It does not jailbreak the console, start a missing elfldr, or make Debug Settings alone sufficient.
- It does not mean GitHub Pages can communicate directly with the PS5 through port 9021.
- It is **not yet hardware-verified** on the owner's PS5; script behavior must be confirmed in iSH and on the console.
- It does not install arbitrary game content. It only sends the two upstream firmware-14.00 homebrew payloads described above.

Source: [MotoSquid PS5-Kraken-Jailbreak](https://github.com/MotoSquid/PS5-Kraken-Jailbreak) `host.py`, upstream 14.00 HEN and kstuff artifacts.
