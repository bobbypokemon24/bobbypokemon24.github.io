# PS5 Work Bridge v0.1 — Read-only prototype

**Status: Deployed on Cloudflare Workers Free. The live health check, signed-out dashboard, and rejection of unauthorized snapshot reads and uploads are verified. Authenticated live login/upload and physical iPhone operation are not yet verified.**

Deployment verification (December 22, 2026): the Worker is connected to `main` with `ps5-work-bridge/worker` as its build root, `SNAPSHOTS` is bound to Workers KV, and all three runtime secrets are encrypted. Live checks returned `200` for `/health` and the signed-out login page, `401` for an unauthenticated read or upload, and `404` for an unknown route. All eight offline Worker tests passed. No console data was used in these checks.

This project is the first safe step toward letting ChatGPT Work interact with a PS5 Slim on firmware 14.00 running AniketosHEN 0.04w. It deliberately **does not control the console**: it publishes snapshots you manually request from your iPhone. No persistent network bridge, proxy to port 5055, game launches, kernel operations, memory edits, payload execution, file operations, save manipulation, or power controls are implemented.

## Architecture

```
PS5 AniketosHEN API (local http://PS5-IP:5055)
          |
          | Safari on the same Wi-Fi; existing local browser session
          v
iPhone Shortcut "Run JavaScript on Web Page" (read GET /api/v1/console)
          |
          | Strict allowlist: temperatures, fan, FPS, memory, free storage,
          | uptime, firmware, HEN version, and three service booleans.
          | Excludes console/account IDs, IP, cookies, PIN, serial, MAC.
          v
iPhone Shortcut "Get Contents of URL" (HTTPS POST + separate ingest token)
          |
          v
Cloudflare Worker + KV (sanitizes AGAIN and saves latest for up to 24h)
          |
          | Long password, HttpOnly 20-minute session
          v
Protected read-only dashboard / JSON -> ChatGPT Work cloud browser
```

Snapshots show a server timestamp; marked **STALE after 10 minutes**. They are **not live PS5 monitoring**. Once stored, they expire from KV after 24 hours.

## Files

- [Worker source](worker/src/worker.js) — no dependency on AniketosHEN beyond snapshot schema, no console connectivity.
- [iPhone Safari JavaScript](shortcuts/safari-snapshot.js) — the complete script for the Shortcuts Share Sheet action; returns an allowlisted JSON **text string**, no secrets.
- [Offline Node tests](worker/tests/worker.test.mjs) — authentication, input sanitization, no remote commands, session security.
- [Worker config](worker/wrangler.toml) — Cloudflare configuration and KV binding placeholder.
- [GitHub Actions tests](../.github/workflows/ps5-work-bridge-tests.yml) — offline tests only, **no automatic Cloudflare deployment**.

## Before setup: protect your PS5

On your PS5 open **AniketosHEN Toolbox -> Connect from PC & Phone -> Access**, create a web-access PIN, and keep **Access without approval OFF**. Your previous `/api/v1/health` showed `pin:false`. This matters because anyone on your Wi-Fi could otherwise access substantial portions of AniketosHEN. Never share that PIN, console session cookies, or paired-device tokens in ChatGPT, GitHub, or Cloudflare.

Leave the web server on only while needed. Do not expose the private PS5 IP/port 5055 to the public internet. This prototype needs only normal Safari access within your home Wi-Fi; it does not touch any exploit or HEN payload.

## Deploy Cloudflare Worker on the free plan (iPhone Safari)

**For a fresh deployment:** Sign in to your own Cloudflare account. If the Worker is already deployed and shows all three encrypted runtime secrets, skip to the iPhone setup. Keep the two client credentials somewhere private before saving them in Cloudflare; Cloudflare will not show their values again.

1. In [Cloudflare Dashboard](https://dash.cloudflare.com/) (Safari), open **Workers & Pages**, select **Create**, and use the **GitHub repository integration** for `bobbypokemon24/bobbypokemon24.github.io`. Cloudflare UI labels can change.
2. Set **Root directory** to `ps5-work-bridge/worker`. Configure the build/deploy command `npx wrangler deploy` (install dependencies with `npm install` if the integration requires a separate build command). The project already has `package.json` and `wrangler.toml`.
3. **KV is auto-provisioned.** The repository's `worker/wrangler.toml` now contains `[[kv_namespaces]] binding = "SNAPSHOTS"` without a namespace ID. Cloudflare Wrangler v4.45+ can create and bind that KV namespace on deploy. The generated ID stays in your Cloudflare dashboard and is not written to GitHub by cloud-connected builds. Do **not** add a placeholder ID or manually create a duplicate namespace just to make this deployment work.
4. **Worker name must match.** In your Cloudflare connected build, the selected name was `bobbypokemon24-github-io`. The repository config now uses that exact Worker name. If you later rename the Worker in Cloudflare, change `name` in `wrangler.toml` accordingly. Cloudflare may create an update PR for mismatches.
5. In Worker **Settings -> Variables and Secrets**, create **three separate encrypted secrets** with independently generated random values, at least 24 characters each:
   - `INGEST_TOKEN` — allows uploading the minimal snapshot; only the iPhone Shortcut needs it.
   - `READ_PASSWORD` — dashboard login; never put it in source code.
   - `SESSION_KEY` — secret key used by Worker to sign login cookies; not used on iPhone.
6. Deploy. Use its assigned `https://<your-worker>.workers.dev/health` to confirm `{"service":"ps5-work-bridge","mode":"snapshot-only","api":1}`. This health check does **not** confirm the secrets/KV are configured; a missing secret or binding will make the dashboard return `NOT_CONFIGURED`.
7. Stay on Cloudflare's **free** plan. Verify Workers and KV usage quotas in your dashboard; never purchase or upgrade for this prototype.

**Never send these secrets to ChatGPT, paste them into issues, or commit them to GitHub.** If you accidentally expose an ingest token, rotate it in Cloudflare and in the Shortcut.

### Troubleshooting the original Cloudflare deploy failure

The December 22, 2026 build previously failed with **Cloudflare API code 10042** because `wrangler.toml` contained the literal, invalid KV namespace ID `REPLACE_WITH_YOUR_KV_NAMESPACE_ID`. The log also showed a Worker name mismatch (`ps5-work-bridge` versus the name chosen in Cloudflare, `bobbypokemon24-github-io`).

**Both configuration errors are corrected in GitHub**: the Worker name matches, and `SNAPSHOTS` has no ID so the current Wrangler can auto-provision KV. The Git connection should deploy the updated commit automatically; check **Workers & Pages → bobbypokemon24-github-io → Deployments/Builds**. If the next build is still failing, copy only the relevant *error lines* (never secrets).

Once successfully deployed, you should still configure `INGEST_TOKEN`, `READ_PASSWORD`, and `SESSION_KEY` as encrypted Worker secrets. A successful build without those does **not** mean the dashboard will work: it returns `NOT_CONFIGURED` until all three are set.

Cloudflare documentation: [Wrangler automatic provisioning](https://developers.cloudflare.com/workers/wrangler/configuration/#automatic-provisioning) and [Workers Builds](https://developers.cloudflare.com/workers/ci-cd/builds/).

### Make the iPhone Shortcut

The iPhone is your *manual* bridge—no computer needed for this phase.

1. Open **Shortcuts** -> **+** -> name it **Send PS5 Snapshot**. Under shortcut settings/details enable **Show in Share Sheet** and accept **Safari Web Pages** as input.
2. Add **Run JavaScript on Web Page**, using **Shortcut Input** (the Safari page) as its input. Copy the entire [safari-snapshot.js](shortcuts/safari-snapshot.js) script into its JavaScript editor. The script calls `completion(JSON.stringify(...))` and **does not upload or change anything on the PS5**.
3. Add **Get Contents of URL**. URL: `https://<your-worker>.workers.dev/api/ingest`; Method: **POST**. Set headers `Content-Type: application/json` and `Authorization: Bearer <your-ingest-token>`, where the token is saved only in your personal Shortcut. Configure Request Body as **File**, using the text output from **Run JavaScript on Web Page**. It must be the exact JSON string produced by that action, not a form field or a JSON wrapper.
4. Optionally add **Show Result** to display the Worker's response (`{"ok":true,...}` means snapshot stored). If the JavaScript reports `PS5_SNAPSHOT_UNAVAILABLE`, do **not** upload it or assume the console is offline; check the Safari session.
5. On iPhone Safari, open your **PS5's AniketosHEN dashboard**, connect to the **same Wi-Fi as the PS5** and sign in if you enabled a PIN. Tap **Share -> Send PS5 Snapshot**.
6. If upload succeeds, open `https://<your-worker>.workers.dev/`, sign in with `READ_PASSWORD` and verify temperatures and service status. The dashboard is **saved data**, and not evidence that HEN is online now.

**Caveat:** Safari and iOS Shortcuts do not provide a persistent background process. The Shortcut must run manually; the specific steps and action labels may vary by iOS version and are **not physically tested** on the user's iPhone yet. Running JavaScript on a local `http://` site is expected to work in the Safari Share Sheet, but API/session behavior must be verified.

### Use with ChatGPT Work

Open ChatGPT **Work** mode, navigate its cloud browser to the protected Worker URL and sign in yourself with `READ_PASSWORD`. Work can then inspect the saved dashboard. **This is not equivalent to controlling the PS5** and does not let Work access its local network.

A future phase could use a carefully authenticated tool server and explicit PS5 approval of each requested action. That phase requires a real always-running bridge or a reviewed on-console agent, and will only be developed after read-only connectivity is reliable.

## Testing

Run in Node 22+ under `ps5-work-bridge/worker`:

```sh
node --check src/worker.js
node --check tests/worker.test.mjs
node --check ../shortcuts/safari-snapshot.js
node --test tests/*.test.mjs
```

The CI workflow automatically runs these offline tests on changes to the bridge. No tests access the physical console, Cloudflare, or public internet.

## Threat model and limitations

- `/api/ingest` uses an independent upload token, accepts **only JSON snapshots**, and strips unknown fields such as IP and serial. It does not support commands, even when provided such input.
- The Worker never connects to PS5 port 5055; neither can GitHub Pages. The source repo is public, so **no secrets belong in the repo**.
- The dashboard requires its own long password and uses an HMAC-signed, Secure, HttpOnly, SameSite=Strict cookie valid for 20 minutes.
- Strong randomly generated secrets (24+ characters, ideally 32+ random) are essential. Dashboard password login is **not independently rate-limited** in this prototype. Cloudflare security controls and future rate limiting would be required before exposing a control-capable service.
- Work may hold a temporary authenticated browser session; do not log in from shared machines or paste credentials into the chat.
- Anyone with the ingest token can submit false snapshots; never treat a snapshot as cryptographic proof of PS5 state.
- Cloudflare KV has consistency and per-key write limitations: **do not run rapid repeated uploads**. This is a manually triggered, low-rate prototype.
- HEN 14.00 itself is experimental; avoid rest mode, forced shutdowns, or repeating payload loads while testing the bridge.

**References**

- [Official AniketosHEN /api/v1 documentation](https://github.com/xS3Cx/AniketosHEN/blob/main/docs/remote-api.md)
- [Cloudflare Workers KV limits](https://developers.cloudflare.com/kv/platform/limits/)
- [Cloudflare Git integration](https://developers.cloudflare.com/workers/ci-cd/builds/)
- [Apple Shortcuts: Run JavaScript on Web Page](https://support.apple.com/guide/shortcuts/apd218e2187d/ios)
