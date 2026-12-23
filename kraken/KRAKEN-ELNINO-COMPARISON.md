# Kraken 14.00 and ElNino loader comparison (2026-12-23)

## Sources checked
- [Kraken host.py](https://github.com/MotoSquid/PS5-Kraken-Jailbreak/blob/main/host.py)
- [Kraken README](https://github.com/MotoSquid/PS5-Kraken-Jailbreak/blob/main/README.md)
- [ElNino source](https://github.com/BreadJS/elnino)
- [ElNino boot.fast.js](https://github.com/BreadJS/elnino/blob/main/src/native/boot.fast.js)
- [Official PS5 elfldr](https://github.com/ps5-payload-dev/elfldr)

## Findings
1. Both exploit chains are PS5 browser-first, but the exploit's privileged native syscall/ROP chain is responsible for bootstrapping the loader. A normal website script does not automatically gain a raw TCP socket.
2. ElNino's `boot.fast.js` retrieves `elfldr.elf` using sync XHR with relative-path fallback and checks ELF magic (0x7F 'ELF') before writing it into the native loader's memory. This is **not** the same as loading HEN into an already jailbroken PS5.
3. ElNino currently lists firmware 14.00 through 14.23, but mixed real-world success reports and firmware-specific exploit assumptions make swapping ElNino internals into Kraken inappropriate without hardware qualification.
4. Kraken probe757 already starts an `elfldr`/socksrv on port 9021. The project's proven 14.00 `host.py` sequence sends raw kstuff P3 ELF over TCP 9021, waits for an installation marker, waits for the User's Guide to disappear, sends HEN ELF over TCP 9021, and checks HEN services (9048/5055).
5. The standard `ps5-payload-dev/elfldr` explicitly documents both raw TCP ELF uploads and HTTP `?uri=` fetch. The latter is a supported loader feature, but needs verification that the exact Kraken/ElNino loader build exposes this path and that PS5 WebKit can navigate to it.
6. ElNino carries its own `elfldr.elf` and (in the repository) Payload Manager v0.6.6. Those assets are separate from the Kraken 14.00 HEN bootstrapper; we should not assume ElNino includes or automatically starts AniketosHEN.

## Implementation here
- `kraken/kraken-bridge.py`: independent native-TCP bridge for Android Termux, following Kraken's payload order, hashing payloads, waiting for the PS5 Home screen, detecting service availability, and blocking uncertain retries.
- `kraken/index.html`: PS5 native static launcher, host bridge diagnostics, and explicit staged localhost HTTP fetch actions.
- Retain separate exploit engines. Do not automatically run Kraken and ElNino kernel chains on the same boot.
- No claim of hardware-tested success until a retail PS5 Slim 14.00 run confirms HEN and ShellUI/Toolbox.

## Future qualification
- Verify browser can access host LAN UI from PS5 User's Guide.
- Verify port 9021 actually accepts HTTP `?uri=` on *this* PS5 loader build (not merely raw TCP).
- Capture kstuff completion marker and HEN 5055/9048 reachability.
- Verify HEN ShellUI/Toolbox from PS5 Home, and compare with expected 14.00 outputs.
