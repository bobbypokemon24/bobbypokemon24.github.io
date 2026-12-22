#!/usr/bin/env python3
"""Apply the reviewed static Pages HEN safety overlay to upstream Inkjet.

No exploit engine, kernel offsets, payload, ELF, or ROP files are modified.
This runs AFTER copying the pinned upstream browser files in CI.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
index = root / "index.html"
main = root / "src" / "main.js"

html = index.read_text(encoding="utf-8")
html_anchor = """        <button id="btn-hen" type="button" hidden disabled>Load HEN</button>"""
if html.count(html_anchor) != 1:
    raise SystemExit("Unexpected Inkjet HEN button markup; refusing overlay")
html = html.replace(
    html_anchor,
    html_anchor + """
        <button id="btn-existing-jb" type="button">Already have ★Debug Settings (HEN only)</button>""",
    1,
)
panel_anchor = """      <div id="payloads" hidden></div>"""
if html.count(panel_anchor) != 1:
    raise SystemExit("Unexpected Inkjet payload panel markup; refusing overlay")
panel = """
      <section id="hen-guide" hidden role="status" aria-live="polite"
        style="border:1px solid #d29d56;border-radius:8px;padding:12px;margin:12px 0;color:#ffe9c9;background:#2f251b;font:13px/1.5 system-ui,sans-serif">
        <strong>HEN handoff: check the result before retrying</strong>
        <p id="hen-diagnostic-detail">No HEN handoff attempted in this session.</p>
        <div id="hen-observation-controls" style="margin:10px 0">
          <button type="button" id="hen-confirm-visible">I see AniketosHEN on Home</button>
          <button type="button" id="hen-confirm-missing">I checked; Toolbox not visible</button>
        </div>
        <p id="hen-observation-result">No device observation recorded for this session.</p>
        <p>After any uncertain result, check the Home screen for Toolbox. A browser/network error does NOT prove that the HEN payload was not received.</p>
        <a id="hen-direct-link" hidden rel="noreferrer" style="color:#9fdcff"
           href="#hen-direct-disabled">Optional direct loader navigation (advanced; one manual attempt)</a>
        <p>Only use the direct link on the PS5 itself, and only after checking HEN is not already active.
           It opens the console's local HTTP loader instead of an XHR request. The Guide might block this navigation.
           HEN remains experimental and has unresolved Safe Mode/data-loss reports.</p>
      </section>"""
html = html.replace(panel_anchor, panel_anchor + panel, 1)
# Unverified browser responses are not terminal failures: use amber, not red.
style_anchor = "    </style>"
if html.count(style_anchor) != 1:
    raise SystemExit("Unexpected Inkjet stylesheet; refusing overlay")
html = html.replace(style_anchor, "      #status.warn { color:#ffd28b; }\n" + style_anchor, 1)
index.write_text(html, encoding="utf-8")

source = main.read_text(encoding="utf-8")
begin_anchor = "function inkjetLoadHenUrl(url) {"
end_anchor = "function inkjetPollHenHost() {"
if source.count(begin_anchor) != 1 or source.count(end_anchor) != 1:
    raise SystemExit("Upstream Inkjet HEN function changed; refusing code overlay")
start = source.index(begin_anchor)
end = source.index(end_anchor, start)
original = source[start:end]
if "setTimeout(attempt, 600)" not in original or "http://127.0.0.1:9021/?uri=" not in original:
    raise SystemExit("Upstream HEN retry/URI semantics changed; refusing unreviewed overlay")

replacement = """// Static GitHub Pages edition: a response error can be an opaque CORS/
// browser failure even if the PS5 loader received the request. NEVER silently
// resend a side-effecting HEN bootstrapper load.
function inkjetHenUnverified(message) {
  // The response can fail after successful delivery. Distinguish UNKNOWN
  // from a confirmed HEN failure, and require checking Home before resending.
  inkjetSetHenBusy(false);
  if (inkjet.henBtn) {
    inkjet.henBtn.disabled = true;
    inkjet.henBtn.textContent = 'Check Home first';
  }
  inkjetSetStatus(message, 'warn');
}

function inkjetObserveHenVisible() {
  // Only a user observation; this callback never triggers any network load.
  inkjet.henUserConfirmed = true;
  inkjetSetHenBusy(false);
  if (inkjet.henBtn) {
    inkjet.henBtn.disabled = true;
    inkjet.henBtn.textContent = 'HEN visible — no reload needed';
  }
  inkjetSetStatus('AniketosHEN visible on Home (confirmed by you). No further loading needed.', 'ok');
  inkjetHenHandoffDetail('AniketosHEN is visible on Home, as you reported. A previous browser error was not proof of failure.', '', false);
  const result = document.getElementById('hen-observation-result');
  if (result) result.textContent = 'Device observation: HEN visible (user-confirmed, not remotely verified).';
}

function inkjetObserveHenMissing() {
  // Absence of a visible Toolbox does not prove HEN is inactive.
  inkjet.henUserConfirmed = false;
  if (inkjet.henBtn) {
    // Never unlock a second HEN send while the first is still pending.
    inkjet.henBtn.disabled = inkjet.henBusy || !inkjet.jailbroken;
    inkjet.henBtn.textContent = inkjet.henBusy ? 'HEN request pending — check Home' : 'Load HEN (manual retry)';
  }
  inkjetSetStatus('Toolbox not visible (your observation). HEN runtime status is still unknown; a retry is optional and risky.', 'warn');
  const result = document.getElementById('hen-observation-result');
  if (result) result.textContent = 'Device observation: Toolbox not visible. This does not prove the HEN payload failed.';
}

function inkjetHenHandoffDetail(message, url, offerDirect) {
  const panel = document.getElementById('hen-guide');
  const detail = document.getElementById('hen-diagnostic-detail');
  const link = document.getElementById('hen-direct-link');
  if (panel) panel.hidden = false;
  if (detail) detail.textContent = String(message);
  if (link) {
    link.hidden = !offerDirect;
    if (offerDirect) {
      link.href = 'http://127.0.0.1:9021/?uri=' + encodeURIComponent(url);
    } else {
      link.removeAttribute('href');
    }
  }
}

function inkjetLoadHenUrl(url) {
  if (inkjet.henBusy || inkjet.henUserConfirmed) return;
  inkjetSetHenBusy(true);
  inkjetHenHandoffDetail('One HEN request has been initiated. Check Home for the Toolbox; do not send again based only on the browser result.', url, false);
  inkjetSetStatus('HEN handoff requested once. Do not press Load HEN again until you check Home.', 'busy');
  let settled = false;
  const target = 'http://127.0.0.1:9021/?uri=' + encodeURIComponent(url) + '&t=' + Date.now();
  try {
    const xhr = new XMLHttpRequest();
    xhr.open('GET', target, true);
    xhr.timeout = 120000;
    xhr.onload = function () {
      if (settled || inkjet.henUserConfirmed) return;
      settled = true;
      const text = String(xhr.responseText || '');
      const bootDone = text.indexOf('boot step: done') >= 0;
      const welcome = text.toLowerCase().indexOf('welcome to aniketoshen') >= 0;
      inkjetReport('HEN_PULL', 'single=1|outcome=response|http=' + xhr.status +
        '|body=' + text.length + '|boot=' + (bootDone ? 1 : 0) + '|welcome=' + (welcome ? 1 : 0));
      if (bootDone || welcome) {
        inkjetSetHenReady('HEN startup marker received from loader. Return to Home to check Toolbox.');
        if (inkjet.henBtn) {
          inkjet.henBtn.disabled = true;
          inkjet.henBtn.textContent = 'Check Toolbox on Home';
        }
        inkjetHenHandoffDetail('The loader response contained a HEN startup marker. Console Toolbox is still unverified until you see it on Home. Select I see AniketosHEN after checking.', url, false);
      } else {
        inkjetHenUnverified('HEN response unverified (HTTP ' + xhr.status + '). Check Home before another request.');
        inkjetHenHandoffDetail('Loader HTTP ' + xhr.status + ' returned without a HEN startup marker. This does not establish whether HEN ran. Do not automatically retry.', url, true);
      }
    };
    xhr.onerror = function () {
      if (settled || inkjet.henUserConfirmed) return;
      settled = true;
      inkjetReport('HEN_PULL', 'single=1|outcome=browser-error');
      inkjetHenUnverified('HEN response unverified: browser/network error. The loader may have received the request.');
      inkjetHenHandoffDetail('Browser error. HTTPS-to-local-HTTP, access controls, or loader connectivity may be involved. The request might already have reached the PS5. Check Home before using the optional direct link.', url, true);
    };
    xhr.ontimeout = function () {
      if (settled || inkjet.henUserConfirmed) return;
      settled = true;
      inkjetReport('HEN_PULL', 'single=1|outcome=timeout');
      inkjetHenUnverified('HEN response unverified: timeout. The payload may have reached your console.');
      inkjetHenHandoffDetail('No completed browser response before timeout. The payload might still be executing or waiting for Home. Check the console before retrying.', url, true);
    };
    xhr.send();
  } catch (error) {
    if (settled || inkjet.henUserConfirmed) return;
    settled = true;
    inkjetHenUnverified('HEN result unknown: browser could not confirm whether the request was sent.');
    inkjetHenHandoffDetail('Browser raised ' + String((error && error.name) || 'an error') +
      ' before the outcome could be confirmed. Check Home first. No automatic fallback will run.', url, true);
  }
}

function inkjetUseExistingJailbreak() {
  if (inkjet.running || inkjet.henBusy) return;
  // Manual user observation of Debug Settings, not network proof of 9021.
  inkjet.jailbroken = true;
  if (inkjet.jailbreakBtn) {
    inkjet.jailbreakBtn.disabled = true;
    inkjet.jailbreakBtn.textContent = 'Jailbreak reported active';
  }
  if (inkjet.henBtn) {
    inkjet.henBtn.hidden = false;
    inkjet.henBtn.disabled = false;
    inkjet.henBtn.textContent = 'Load HEN (manual)';
  }
  const button = document.getElementById('btn-existing-jb');
  if (button) button.disabled = true;
  inkjetSetStatus('Existing Debug Settings acknowledged (user report). No exploit rerun. HEN/port 9021 still unverified.', 'busy');
  inkjetHenHandoffDetail('You reported Debug Settings are visible. If AniketosHEN is also visible, confirm it here instead of loading HEN again.', '', false);
}

"""
source = source[:start] + replacement + source[end:]
init_anchor = """  if (inkjet.henBtn) inkjet.henBtn.addEventListener('click', inkjetLoadHen);"""
if source.count(init_anchor) != 1:
    raise SystemExit("Unexpected Inkjet init event binding; refusing overlay")
source = source.replace(
    init_anchor,
    init_anchor + """
  const existingButton = document.getElementById('btn-existing-jb');
  if (existingButton) existingButton.addEventListener('click', inkjetUseExistingJailbreak);
  const henVisible = document.getElementById('hen-confirm-visible');
  if (henVisible) henVisible.addEventListener('click', inkjetObserveHenVisible);
  const henMissing = document.getElementById('hen-confirm-missing');
  if (henMissing) henMissing.addEventListener('click', inkjetObserveHenMissing);""",
    1,
)
# The upstream /inkjet/status endpoint is LAN-host-only and does not exist on GitHub Pages.
# Skip false website-state checks, do not automatically start HEN or exploit.
refresh = """  inkjetRefreshState().then(() => {
    if (globalThis.AUTO_JAILBREAK === true && !inkjet.jailbroken) {
      setTimeout(inkjetStartJailbreak, 50);
    } else if (globalThis.HEN_AUTO_LOAD === true && inkjet.jailbroken && !inkjet.henBusy && !(inkjet.hostState && inkjet.hostState.shellui)) {
      setTimeout(inkjetLoadHen, 50);
    }
  });
  inkjet.stateTimer = setInterval(inkjetRefreshState, 4000);"""
if source.count(refresh) != 1:
    raise SystemExit("Unexpected LAN-host state polling logic; refusing overlay")
source = source.replace(refresh, """  if (globalThis.HEN_AUTOLOAD_URL) {
    inkjetSetStatus('Standalone GitHub Pages mode: use Jailbreak only if needed, or select Already have Debug Settings. HEN never autoloads.', '');
  } else {
    inkjetRefreshState().then(() => {
      if (globalThis.AUTO_JAILBREAK === true && !inkjet.jailbroken) {
        setTimeout(inkjetStartJailbreak, 50);
      } else if (globalThis.HEN_AUTO_LOAD === true && inkjet.jailbroken && !inkjet.henBusy && !(inkjet.hostState && inkjet.hostState.shellui)) {
        setTimeout(inkjetLoadHen, 50);
      }
    });
    inkjet.stateTimer = setInterval(inkjetRefreshState, 4000);
  }""", 1)
main.write_text(source, encoding="utf-8")
print("Applied static Kraken HEN safety: no automatic retry, user-confirmed HEN state, explicit unknown result, manual fallback.")
