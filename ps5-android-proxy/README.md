# Android → PS5 User Guide proxy (no root, $0)

**Status:** experimental on PS5 Slim firmware **14.00**. This is a local **HTTP proxy**, not a DNS server, jailbreak, HEN installer, firmware-update blocker or persistent service. It opens a **navigation page** to our pinned Kraken GitHub Pages launcher. It does not automatically load a payload.

Source: [server.py](server.py). Historic [PS5Prxy v0.3](https://github.com/LiEnby/PS5Prxy/releases) and [PSDevWiki modal browser HTTPS bypass](https://www.psdevwiki.com/ps5/Vulnerabilities) describe a way to answer HTTPS \`CONNECT manuals.playstation.net:443\` with a clear-text HTTP redirect to a local HTTP page. The method was confirmed on PS5 **2.02**, **not** verified on PS5 **14.00**.

This proxy is intentionally scoped to *one specific PS5 LAN IPv4 address*, configured as \`--allow-ip\`. Never expose port 8080 to the public Internet or configure Spectrum port forwarding. Any other traffic forwarded through the proxy is **not modified or decrypted**. Do not use it to log in to financial, PSN or other sensitive websites. Disable the proxy after testing.

## 1. Setup Android on Spectrum Wi-Fi

1. Connect your Android and PS5 to the **same normal Spectrum Wi-Fi**, not guest Wi-Fi or isolated clients. The PS5 can use Ethernet if it reaches the Android on the same LAN.
2. Install [Termux from F-Droid](https://f-droid.org/packages/com.termux/) or [Termux's official GitHub releases](https://github.com/termux/termux-app/releases). No Android root access required. Keep the Android unlocked/awake during the test and disable battery optimization for Termux if it is stopped by Android.
3. On Android: **Wi-Fi → connected network → Network details → IP address**, find its local IPv4 address, for example \`192.168.1.50\`. (Some Android devices show this in *Settings → About phone → Status*.)
4. On PS5: **Settings → Network → Connection Status → View Connection Status**, find **IP Address**, for example \`192.168.1.60\`. You need the PS5's IPv4 address, not its public Internet address.

In Termux run:

\`\`\`sh
pkg update
pkg install python curl
curl -fsSL https://raw.githubusercontent.com/bobbypokemon24/bobbypokemon24.github.io/main/ps5-android-proxy/server.py -o server.py
python server.py --phone-ip 192.168.1.50 --allow-ip 192.168.1.60 --port 8080
\`\`\`

**Replace both sample addresses** with the actual Android and PS5 IPv4 addresses. Leave the Termux session running; you should see \`Android PS5 proxy listening on 0.0.0.0:8080\`. Android and PS5 must be on a network permitting peer-to-peer LAN traffic.

## 2. Set PS5 proxy (do not change DNS)

On PS5 open **Settings → Network → Settings → Set Up Internet Connection**; highlight your connection, press **Options → Advanced Settings**, and set:

| Field | Value |
| --- | --- |
| IP Address Settings | Automatic (unchanged) |
| DNS Settings | **Keep your existing setting** for this first test |
| Proxy Server | **Use** |
| Address | Your **Android** local IPv4 address (example: \`192.168.1.50\`) |
| Port | \`8080\` |

Save, then open **Settings → User's Guide, Health & Safety, and Other Information → User's Guide**. If the HTTPS CONNECT workaround is supported, the Android Termux console logs a request for \`manuals.playstation.net\`; PS5 is redirected to a local HTTP landing page with a link to \`https://bobbypokemon24.github.io/kraken/\`. Select the link to navigate.

Depending on firmware, the PS5 may refuse the cleartext redirect, show a trust warning, continue to an unrelated URL, or never contact the proxy. **Do not disable TLS verification or accept a random certificate**. The CONNECT technique is historically documented, not certified for firmware 14.00. No exploit needs to be run just to test navigation.

### What a normal result looks like

\`\`\`
Android PS5 proxy listening on 0.0.0.0:8080
Only PS5 192.168.1.60 is authorized
User Guide destination: https://bobbypokemon24.github.io/kraken/
Android landing page: http://192.168.1.50:8080/landing
\`\`\`

A \`301\` redirect for a \`CONNECT manuals.playstation.net:443\` request means only that the proxy received a matching browser request. A PS5 screen showing the navigation page is stronger evidence, but **neither proves that Kraken, HEN or kstuff works**.

## 3. If it fails

- **No logs in Termux:** Wrong PS5/Android IP, PS5 proxy setting not saved, Android background process stopped, wrong port, Spectrum guest Wi-Fi / client isolation, or firewall.
- **403:** The request came from a device other than \`--allow-ip\`. Recheck PS5 IP in Connection Status.
- **Redirect appears but GitHub never opens:** The PS5 User Guide modal may block external HTTPS navigation on this firmware. This is a browser limitation; changing DNS again may not solve it.
- **PS5 Internet Connection Test/PSN fails:** The test proxy is intentionally basic and cannot guarantee every PSN protocol. **Disable proxy** and return to previous working settings for normal use.
- **Still shows old Kraken:** Note whether Termux logs a CONNECT to \`manuals.playstation.net\`. If it doesn't, PS5 might use another manual host or the proxy was not applied.

## 4. Revert completely

On PS5: **Settings → Network → Settings → Set Up Internet Connection → Options → Advanced Settings → Proxy Server → Do Not Use**. Leave DNS as it was. On Android, press **Ctrl+C** in Termux to stop the Python process. Remove \`server.py\` if you no longer want it.

**No Spectrum router modification, rooting, public DNS server, port forwarding, firmware update, payload injection or additional paid service is needed.** Back up important data and keep automatic system-software updates disabled if retaining 14.00 is essential to you.
