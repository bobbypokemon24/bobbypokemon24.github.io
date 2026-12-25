//#region Errors
window.onerror = function (message, source, line, column, error) {
  let msg = message;

  if (error && error.stack) {
    msg += `\n${error.stack}`;
  } else {
    msg += `\n@${source}:${line}:${column}`;
  }

  logger.error(msg);
  return true;
};

window.onunhandledrejection = function (event) {
  const err = event.reason;

  let msg = err && err.message ? err.message : String(err);

  if (err && err.stack) {
    msg += `\n${err.stack}`;
  }

  logger.error(msg);
};
//#endregion

//#region Loader
const LOAD_TIMEOUT_MS = 15000;
const CACHE_TAG = String(Date.now());

function load_script(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    const timer = setTimeout(() => {
      cleanup();
      reject(new Error(`Timeout loading script: ${src}`));
    }, LOAD_TIMEOUT_MS);

    function cleanup() {
      clearTimeout(timer);
      script.onload = null;
      script.onerror = null;
      script.remove();
    }

    script.src = src.includes('?') ? src : `${src}?v=${CACHE_TAG}`;
    script.onload = () => {
      cleanup();
      resolve();
    };
    script.onerror = () => {
      cleanup();
      reject(new Error(`Failed to load script: ${src}`));
    };

    document.head.appendChild(script);
  });
}

async function fetch_poc_source() {
  const name =
    typeof globalThis.POC_SCRIPT === 'string' && globalThis.POC_SCRIPT ? globalThis.POC_SCRIPT : 'payload.js';
  const response = await fetch(`src/poc/${name}?v=${CACHE_TAG}`);
  if (!response.ok) throw new Error('POC_FETCH_' + response.status);
  globalThis.POC_SOURCE = await response.text();
  globalThis.POC_SOURCE_NAME = name;
}
//#endregion

//#region Bootstrap
async function main() {
  // Cache-bust every asset: the Guide caches repeated asset URLs across
  // page loads AND reboots, so a static URL silently serves a stale file
  // after edits (proven 2026-12-09: patched boot.js never took effect).
  await load_script('src/core.js?v=' + Date.now());
  logger.init();

  version.init();

  if (version.console !== 5) throw new Error(`Unsupported console ${version.console}`);

  await load_script(`src/firmware/offsets/${FW_VERSION}.js?v=${Date.now()}`);
  if (typeof OFFSETS === 'undefined' || OFFSETS.firmware !== FW_VERSION) {
    throw new Error(`Offsets do not match firmware ${FW_VERSION}`);
  }
  if (OFFSETS.calibrated === false) {
    logger.info(`offsets: placeholder values for ${FW_VERSION}`);
  }
  await load_script(`src/firmware/calibration/${FW_VERSION}.js?v=${Date.now()}`);
  if (typeof GEOMETRY === 'undefined' || GEOMETRY.firmware !== FW_VERSION) {
    throw new Error(`Calibration does not match firmware ${FW_VERSION}`);
  }
  if (!GEOMETRY.calibrated) {
    logger.info(`geometry: placeholder values for ${FW_VERSION}`);
  }
  if (FW_VERSION === '14.10' && (globalThis.POC_SCRIPT === 'payload.probe757.js' || globalThis.POC_SCRIPT === 'payload.probe757.exp.js')) {
    globalThis.POC_SCRIPT = 'payload.probe1410.js';
    logger.info('firmware 14.10: selecting payload.probe1410.js');
  }
  await load_script('src/firmware/impl.js?v=' + Date.now());
  await load_script('src/webkit/arw.js?v=' + Date.now());
  await load_script('src/native/boot.js?v=' + Date.now());
  await load_script('src/native/rop.js?v=' + Date.now());
  await load_script('src/native/call.js?v=' + Date.now());
  await load_script('src/native/arena.js?v=' + Date.now());
  await load_script('src/userland.js?v=' + Date.now());

  const result = await arw_main();

  if (!result.ok) {
    logger.error(`verdict: ${result.verdict}`);
    return result;
  }

  logger.info(`pid = ${result.verdict}`);
  if (typeof uaf_exhaust === 'function') {
    try {
      uaf_exhaust();
    } catch (error) {
      const msg = String((error && error.message) || error);
      logger.error('UAF_ERR ' + msg);
      beacon('UAF', 'CTX_ERR|' + msg.slice(0, 80));
      flush_beacons();
    }
  }
  return result;
}
//#endregion

//#region Inkjet launcher UI
const inkjet = {
  status: null,
  jailbreakBtn: null,
  henBtn: null,
  shelluiBtn: null,
  payloads: null,
  running: false,
  jailbroken: false,
  attempted: false,
  henBusy: false,
  shelluiBusy: false,
  henPollTimer: null,
  shelluiPollTimer: null,
  stateTimer: null,
  hostState: null,
  progress: null,
};

function inkjetSetStatus(text, kind) {
  if (!inkjet.status) return;
  inkjet.status.textContent = String(text);
  inkjet.status.className = kind || '';
}

function inkjetShowBanner() {
  // Keep the pre-exploit DOM/heap identical to the calibrated layout. Decoding
  // an <img> before the probe shifts WebKit's bmalloc layout and can break the
  // calibrated THENABLE winner. Insert the banner only after a successful run.
  if (!document.getElementById('kraken-banner-style')) {
    const style = document.createElement('style');
    style.id = 'kraken-banner-style';
    style.textContent =
      '#kraken-banner{display:block;width:calc(100% + 40px);max-width:none;height:auto;' +
      'margin:-18px -20px 12px;border:0;border-radius:0;}' +
      '#status.busy::before{content:"";display:inline-block;width:12px;height:12px;' +
      'margin-right:8px;vertical-align:-1px;border:2px solid #3c7c93;' +
      'border-top-color:#7ee0ff;border-radius:50%;animation:inkjet-spin .8s linear infinite;}' +
      '@keyframes inkjet-spin{to{transform:rotate(360deg)}}' +
      '#inkjet-progress{display:none;position:relative;height:6px;margin:10px 0 2px;' +
      'overflow:hidden;border-radius:3px;background:#22303a;}' +
      '#inkjet-progress.on{display:block;}' +
      '#inkjet-progress::after{content:"";position:absolute;top:0;bottom:0;left:0;' +
      'width:35%;background:linear-gradient(90deg,#2b6678,#7ee0ff);border-radius:3px;' +
      'animation:inkjet-bar 1.1s ease-in-out infinite;}' +
      '@keyframes inkjet-bar{0%{left:-35%}100%{left:100%}}';
    document.head.appendChild(style);
  }
  const panel = document.getElementById('inkjet');
  if (!panel) return;
  if (!document.getElementById('inkjet-progress')) {
    const progress = document.createElement('div');
    progress.id = 'inkjet-progress';
    if (inkjet.status && inkjet.status.parentNode === panel) {
      panel.insertBefore(progress, inkjet.status.nextSibling);
    } else {
      panel.appendChild(progress);
    }
    inkjet.progress = progress;
  }
  if (!document.getElementById('kraken-banner')) {
    const img = document.createElement('img');
    img.id = 'kraken-banner';
    img.src = 'assets/kraken-banner.jpg';
    img.alt = 'Kraken';
    panel.insertBefore(img, panel.firstChild);
  }
  inkjetEnsureShelluiButton();
}

function inkjetEnsureShelluiButton() {
  if (inkjet.shelluiBtn && document.body.contains(inkjet.shelluiBtn)) return;
  if (!document.getElementById('actions')) return;
  let btn = document.getElementById('btn-shellui');
  if (!btn) {
    btn = document.createElement('button');
    btn.id = 'btn-shellui';
    btn.type = 'button';
    btn.hidden = true;
    btn.disabled = true;
    btn.textContent = 'Reset ShellUI';
    btn.title = 'Restart ShellUI and re-inject the Toolbox';
    const actions = document.getElementById('actions');
    if (inkjet.henBtn && inkjet.henBtn.parentNode === actions) {
      actions.insertBefore(btn, inkjet.henBtn.nextSibling);
    } else {
      actions.appendChild(btn);
    }
  }
  inkjet.shelluiBtn = btn;
  btn.addEventListener('click', inkjetResetShellui);
}

function inkjetReport(tag, data) {
  try {
    if (typeof send_beacon_sync === 'function') {
      send_beacon_sync(tag, String(data));
      return;
    }
  } catch (ignore_sync) {}
  try {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `/beacon/${tag}`, false);
    xhr.send(String(data));
  } catch (ignore_async) {}
}

function inkjetSetProgress(on) {
  if (!inkjet.progress) inkjet.progress = document.getElementById('inkjet-progress');
  if (inkjet.progress) inkjet.progress.classList.toggle('on', !!on);
}

function inkjetApplyHostState(state) {
  if (!state || typeof state.jailbroken !== 'boolean') return;
  // Also treat a host-reported live HEN as active so reopening User's Guide
  // while HEN is already running offers Reload HEN without re-jailbreaking.
  const henState = state.hen_status || {};
  const henLive = henState.state === 'live' || henState.state === 'done';
  inkjet.hostState = state;
  if (inkjet.running) return;
  if (state.jailbroken || henLive) {
    inkjet.jailbroken = true;
    if (inkjet.jailbreakBtn) {
      inkjet.jailbreakBtn.disabled = true;
      inkjet.jailbreakBtn.textContent = 'Jailbreak active';
    }
    if (inkjet.henBtn) {
      inkjet.henBtn.hidden = false;
      if (!inkjet.henBusy) {
        inkjet.henBtn.disabled = false;
        inkjet.henBtn.textContent = (state.hen_running || state.shellui || henLive) ? 'Reload HEN' : 'Load HEN';
      }
    }
    inkjetEnsureShelluiButton();
    if (inkjet.shelluiBtn && !inkjet.shelluiBusy) {
      const canReset = !!(inkjet.jailbroken && state.hen_running);
      inkjet.shelluiBtn.hidden = !canReset;
      inkjet.shelluiBtn.disabled = !canReset || inkjet.henBusy;
      inkjet.shelluiBtn.textContent = 'Reset ShellUI';
    }
    if (inkjet.henBusy) return;
    if (inkjet.shelluiBusy) return;
    if (state.shellui) {
      inkjetSetStatus('Jailbreak already active — HEN is running. Back out to Home to show the Toolbox.', 'ok');
    } else if (state.hen_running) {
      inkjetSetStatus('Jailbreak already active — HEN daemon is up but ShellUI/Toolbox is not connected yet. Back out to Home and wait, or press Reload HEN.', 'busy');
    } else if (henLive) {
      inkjetSetStatus((henState.message ? henState.message + ' ' : 'HEN is already live. ') + 'Press Reload HEN, or go to Home for the Toolbox.', 'ok');
    } else {
      const hs = henState;
      const fresh = hs.updated && (Date.now() / 1000 - hs.updated) < 120;
      if (fresh && hs.state && hs.state !== 'idle' && hs.state !== 'live' && hs.message) {
        inkjetSetStatus(hs.message, (hs.state === 'failed' || hs.state === 'stalled') ? 'err' : 'busy');
      } else {
        inkjetSetStatus('Jailbreak already active — press Load HEN.', 'ok');
      }
    }
    return;
  }
  if (!inkjet.attempted && !inkjet.henBusy) {
    if (inkjet.jailbreakBtn) {
      inkjet.jailbreakBtn.disabled = false;
      inkjet.jailbreakBtn.textContent = 'Jailbreak';
    }
    if (inkjet.henBtn) {
      inkjet.henBtn.hidden = true;
      inkjet.henBtn.disabled = true;
      inkjet.henBtn.textContent = 'Load HEN';
    }
    if (inkjet.shelluiBtn) {
      inkjet.shelluiBtn.hidden = true;
      inkjet.shelluiBtn.disabled = true;
    }
    inkjetSetStatus("Ready — press Jailbreak to start the probe.", '');
  }
}

function inkjetRefreshState() {
  return new Promise((resolve) => {
    if (inkjet.running) { resolve(); return; }
    try {
      const xhr = new XMLHttpRequest();
      xhr.open('GET', '/inkjet/status?t=' + Date.now(), true);
      xhr.timeout = 4000;
      xhr.onload = function () {
        try {
          if (xhr.status >= 200 && xhr.status < 300) {
            const state = JSON.parse(xhr.responseText || '{}');
            inkjetApplyHostState(state);
          }
        } catch (ignore_state) {}
        resolve();
      };
      xhr.onerror = function () { resolve(); };
      xhr.ontimeout = function () { resolve(); };
      xhr.send();
    } catch (ignore_xhr) { resolve(); }
  });
}

function inkjetSetHenBusy(busy) {
  inkjet.henBusy = busy;
  if (inkjet.henBtn) {
    inkjet.henBtn.disabled = busy || !inkjet.jailbroken;
    inkjet.henBtn.textContent = busy ? 'Loading HEN…' : 'Load HEN';
  }
  inkjetSetProgress(busy);
}

function inkjetSetHenReady(message) {
  inkjet.henBusy = false;
  if (inkjet.henBtn) {
    inkjet.henBtn.disabled = false;
    inkjet.henBtn.textContent = 'Reload HEN';
  }
  inkjetSetProgress(false);
  inkjetSetStatus(message || 'HEN is up. Press Reload HEN if it did not appear.', 'ok');
}

function inkjetHenFailed(message) {
  inkjetSetHenBusy(false);
  if (inkjet.henBtn) inkjet.henBtn.textContent = 'Retry HEN';
  inkjetSetStatus(message, 'err');
}

function inkjetLoadHenUrl(url) {
  let tries = 0;
  inkjetSetHenBusy(true);
  inkjetSetStatus('Loading HEN — downloading bootstrapper on console… please wait.', 'busy');

  function report(data) {
    inkjetReport('HEN_PULL', data);
  }

  function attempt() {
    tries++;
    let settled = false;
    try {
      const xhr = new XMLHttpRequest();
      const target = 'http://127.0.0.1:9021/?uri=' + encodeURIComponent(url) + '&t=' + Date.now();
      xhr.open('GET', target, true);
      xhr.timeout = 120000;
      xhr.onload = function () {
        if (settled) return;
        settled = true;
        const txt = String(xhr.responseText || '');
        const done = txt.indexOf('boot step: done') >= 0;
        const welcome = txt.indexOf('welcome to AniketosHEN') >= 0;
        report(`tries=${tries}|status=${xhr.status}|len=${txt.length}|done=${done ? 1 : 0}|welcome=${welcome ? 1 : 0}`);
        if (welcome || done) {
          inkjetSetHenReady('HEN is up — welcome to AniketosHEN. Press Reload HEN to reload without re-jailbreaking.');
        } else if (xhr.status >= 200 && xhr.status < 300) {
          inkjetSetHenBusy(false);
          inkjetSetStatus('ELF loader responded, but HEN is not confirmed running. Return Home and check Toolbox before trying again.', 'busy');
        } else {
          inkjetHenFailed(`Load HEN returned HTTP ${xhr.status}. Press Load HEN to retry.`);
        }
      };
      xhr.onerror = function () {
        if (settled) return;
        settled = true;
        report(`tries=${tries}|status=error`);
        inkjetHenFailed('Could not confirm local ELF loader at 127.0.0.1:9021. It may be offline or the browser may block the request. No jailbreak was attempted.');
      };
      xhr.ontimeout = function () {
        if (settled) return;
        settled = true;
        const txt = String(xhr.responseText || '');
        const done = txt.indexOf('boot step: done') >= 0;
        report(`tries=${tries}|status=timeout|len=${txt.length}|done=${done ? 1 : 0}`);
        inkjetHenFailed('HEN response timed out. Startup is UNKNOWN; do not retry in the same boot.');
      };
      xhr.send();
    } catch (error) {
      inkjetHenFailed('Load HEN error: ' + String((error && error.message) || error));
    }
  }

  attempt();
}

function inkjetPollHenHost() {
  const started = Date.now();
  if (inkjet.henPollTimer) clearTimeout(inkjet.henPollTimer);

  function poll() {
    if (!inkjet.henBusy) return;
    try {
      const xhr = new XMLHttpRequest();
      xhr.open('GET', '/hen/status?t=' + Date.now(), true);
      xhr.timeout = 5000;
      xhr.onload = function () {
        if (!inkjet.henBusy) return;
        let st = null;
        try { st = JSON.parse(xhr.responseText || '{}'); } catch (ignore_json) {}
        if (st && (st.state === 'live' || st.state === 'done')) {
          inkjetSetHenReady((st.message || 'HEN is up.') + ' If User’s Guide is still open, back out to Home to show the overlay and Toolbox. Press Reload HEN to reload without re-jailbreaking.');
          return;
        }
        if (st && st.state === 'stalled') {
          inkjetHenFailed((st.message || 'Bootstrapper sent, but HEN did not report ready.') + ' Press Retry HEN to try again without re-jailbreaking.');
          return;
        }
        if (st && st.state === 'failed') {
          inkjetHenFailed((st.message || 'HEN load failed.') + ' Press Retry HEN to try again without re-jailbreaking.');
          return;
        }
        if (st && st.state === 'sent') {
          inkjetSetStatus('Bootstrapper sent — stay on Home while HEN injects the Toolbox.', 'busy');
        } else if (st && st.state === 'booting') {
          inkjetSetStatus('HEN is starting on Home' + (st.message ? ' — ' + st.message : '') + '. Stay on Home while HEN injects the Toolbox.', 'busy');
        } else if (st && st.state !== 'idle' && st.message) {
          inkjetSetStatus(st.message, 'busy');
        } else if (st && st.state === 'idle') {
          inkjetSetStatus('Starting HEN bootstrapper… please wait.', 'busy');
        }
        if (Date.now() - started > 180000) {
          inkjetHenFailed('HEN boot status timed out. Startup is UNKNOWN; check Settings before any new attempt.');
          return;
        }
        inkjet.henPollTimer = setTimeout(poll, 1000);
      };
      xhr.onerror = function () {
        if (inkjet.henBusy) inkjet.henPollTimer = setTimeout(poll, 1500);
      };
      xhr.ontimeout = function () {
        if (inkjet.henBusy) inkjet.henPollTimer = setTimeout(poll, 1500);
      };
      xhr.send();
    } catch (ignore_poll) {
      if (inkjet.henBusy) inkjet.henPollTimer = setTimeout(poll, 1500);
    }
  }

  poll();
}

function inkjetAutoCloseGuide() {
  inkjetReport('GUIDE_AUTO_CLOSE', 'attempt');
  setTimeout(function () {
    try { window.close(); } catch (ignore_close) {}
  }, 80);
  setTimeout(function () {
    inkjetSetStatus('If User’s Guide is still open, back out to Home now — HEN will be sent after it closes.', 'busy');
  }, 700);
}

function inkjetLoadHenHost() {
  inkjetSetHenBusy(true);
  inkjetSetStatus('Requesting HEN — User’s Guide will try to close itself; if it stays open, back out to Home.', 'busy');
  try {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/beacon/HEN_LOAD', true);
    xhr.setRequestHeader('Content-Type', 'text/plain');
    xhr.onload = function () {
      inkjetPollHenHost();
      inkjetAutoCloseGuide();
    };
    xhr.onerror = function () {
      inkjetHenFailed('Could not request HEN from host. Press Load HEN to retry.');
    };
    xhr.send('ui=inkjet&force=1&t=' + Date.now());
  } catch (error) {
    inkjetHenFailed('Could not request HEN from host: ' + String((error && error.message) || error));
  }
}

function inkjetLoadHen() {
  if (!inkjet.jailbroken || inkjet.henBusy || inkjet.shelluiBusy) return;
  if (globalThis.HEN_AUTOLOAD_URL) {
    inkjetLoadHenUrl(globalThis.HEN_AUTOLOAD_URL);
  } else {
    inkjetLoadHenHost();
  }
}

function inkjetSetShelluiBusy(busy) {
  inkjet.shelluiBusy = busy;
  if (inkjet.shelluiBtn) {
    const canReset = !!(inkjet.jailbroken && inkjet.hostState && inkjet.hostState.hen_running);
    inkjet.shelluiBtn.disabled = busy || !canReset;
    inkjet.shelluiBtn.textContent = busy ? 'Resetting ShellUI…' : 'Reset ShellUI';
  }
  if (inkjet.henBtn) {
    inkjet.henBtn.disabled = busy || inkjet.henBusy || !inkjet.jailbroken;
  }
  inkjetSetProgress(busy);
}

function inkjetShelluiResetFailed(message) {
  inkjetSetShelluiBusy(false);
  inkjetSetStatus(message || 'ShellUI reset failed. Try Reload HEN.', 'err');
  inkjetRefreshState();
}

function inkjetPollShelluiReset() {
  const started = Date.now();
  if (inkjet.shelluiPollTimer) clearTimeout(inkjet.shelluiPollTimer);

  function poll() {
    if (!inkjet.shelluiBusy) return;
    try {
      const xhr = new XMLHttpRequest();
      xhr.open('GET', '/inkjet/status?t=' + Date.now(), true);
      xhr.timeout = 5000;
      xhr.onload = function () {
        if (!inkjet.shelluiBusy) return;
        let st = null;
        try { st = JSON.parse(xhr.responseText || '{}'); } catch (ignore_json) {}
        const rs = st && st.shellui_reset ? st.shellui_reset : null;
        if (rs && rs.state === 'done') {
          inkjet.hostState = st;
          inkjetSetShelluiBusy(false);
          inkjetSetStatus(rs.message || 'ShellUI reset — Toolbox reconnected.', 'ok');
          inkjetRefreshState();
          return;
        }
        if (rs && rs.state === 'failed') {
          inkjetShelluiResetFailed(rs.message || 'ShellUI reset failed. Try Reload HEN.');
          return;
        }
        if (rs && rs.message) inkjetSetStatus(rs.message, 'busy');
        if (Date.now() - started > 90000) {
          inkjetShelluiResetFailed('ShellUI reset timed out. Try Reload HEN.');
          return;
        }
        inkjet.shelluiPollTimer = setTimeout(poll, 1000);
      };
      xhr.onerror = function () {
        if (inkjet.shelluiBusy) inkjet.shelluiPollTimer = setTimeout(poll, 1500);
      };
      xhr.ontimeout = function () {
        if (inkjet.shelluiBusy) inkjet.shelluiPollTimer = setTimeout(poll, 1500);
      };
      xhr.send();
    } catch (ignore_poll) {
      if (inkjet.shelluiBusy) inkjet.shelluiPollTimer = setTimeout(poll, 1500);
    }
  }

  poll();
}

function inkjetResetShellui() {
  if (!inkjet.jailbroken || inkjet.henBusy || inkjet.shelluiBusy) return;
  inkjetSetShelluiBusy(true);
  inkjetSetStatus('Resetting ShellUI — Home will restart briefly and the Toolbox will reconnect…', 'busy');
  try {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/beacon/SHELLUI_RESET', true);
    xhr.setRequestHeader('Content-Type', 'text/plain');
    xhr.onload = function () {
      inkjetPollShelluiReset();
    };
    xhr.onerror = function () {
      inkjetShelluiResetFailed('Could not ask the host to reset ShellUI.');
    };
    xhr.send('ui=inkjet&t=' + Date.now());
  } catch (error) {
    inkjetShelluiResetFailed('Could not ask the host to reset ShellUI: ' + String((error && error.message) || error));
  }
}

async function inkjetStartJailbreak() {
  if (inkjet.running || inkjet.jailbroken) return;
  inkjet.running = true;
  inkjet.attempted = true;
  if (inkjet.jailbreakBtn) inkjet.jailbreakBtn.disabled = true;
  if (inkjet.henBtn) { inkjet.henBtn.hidden = true; inkjet.henBtn.disabled = true; }
  if (inkjet.shelluiBtn) { inkjet.shelluiBtn.hidden = true; inkjet.shelluiBtn.disabled = true; }
  inkjetSetStatus('Running jailbreak exploit — keep this page open…', 'busy');
  try {
    const result = await main();
    inkjet.running = false;
    if (result && result.ok && globalThis.PS5_PROBE_SUCCESS === true) {
      inkjet.jailbroken = true;
      inkjetShowBanner();
      inkjetSetStatus(`Jailbreak complete — ready to load HEN (pid ${result.verdict}).`, 'ok');
      if (inkjet.henBtn) {
        inkjet.henBtn.hidden = false;
        inkjet.henBtn.disabled = false;
        try { inkjet.henBtn.focus(); } catch (ignore_focus) {}
      }
      if (globalThis.HEN_AUTO_LOAD === true) setTimeout(inkjetLoadHen, 250);
    } else if (globalThis.PS5_PROBE_GC_STUCK === true) {
      inkjetSetStatus("GC/GPU submit is stuck (EAGAIN). Stop retrying — fully power off the PS5 (normal PS menu power-off), then power on and reopen User's Guide.", 'err');
      if (inkjet.jailbreakBtn) {
        inkjet.jailbreakBtn.disabled = true;
        inkjet.jailbreakBtn.textContent = 'Power off PS5';
      }
      inkjetReport('PROBE_FAIL', 'GC_EAGAIN');
    } else {
      const verdict = result && result.verdict ? result.verdict : 'unknown';
      const reason = globalThis.PS5_PROBE_MESSAGE || verdict;
      inkjetReport('PROBE_FAIL', reason);
      inkjetSetStatus(`Jailbreak failed (${reason}) — close and reopen User's Guide to retry.`, 'err');
    }
  } catch (error) {
    inkjet.running = false;
    inkjetSetStatus(`Jailbreak error: ${String((error && error.message) || error).slice(0, 160)}`, 'err');
  }
}

// Existing-jailbreak HEN-only path: never infer a live loader from ★Debug Settings.
// This needs Kraken's /inkjet/status host endpoint; GitHub Pages does not provide it.
// Static GitHub Pages HEN-only route: an explicit user click sends one
// request to the on-console ELF loader; no jailbreak exploit is executed.
// Static GitHub Pages cannot transmit an ELF to a raw TCP port 9021.
// Instead, an already-running AniketosHEN can expose Web UI on TCP 5055.
// Kraken probe757 has an HTTP URL-fetch mode on localhost 9021.
// Direct TOP-LEVEL navigation avoids cross-origin XHR/CORS/mixed-content
// restrictions that previously made the HEN-only button report false failures.
// Unlike XHR, navigation cannot determine whether HEN successfully booted.
function inkjetCheckExistingJailbreak() {
  const panel = document.getElementById('existing-jb-help');
  if (!panel) return;
  panel.hidden = false;
  inkjetUpdateStageStatus();
  inkjetSetStatus('Already jailbroken: load kstuff P3, then AniketosHEN. Skip anything already running.', '');
}

function inkjetOpenExistingHenWebUi() {
  if (inkjet.running || inkjet.henBusy || inkjet.shelluiBusy) return;
  const button = document.getElementById('existing-jb-recheck');
  const message = document.getElementById('existing-jb-message');
  if (button) button.disabled = true;
  if (message) message.textContent = 'Checking for a compatible Kraken host bridge…';
  inkjetSetStatus('Checking host bridge before requesting HEN…', 'busy');
  const xhr = new XMLHttpRequest();
  let finished = false;
  function stop(reason) {
    if (finished) return;
    finished = true;
    if (button) button.disabled = false;
    if (message) message.textContent = reason;
    inkjetSetStatus(reason, 'err');
  }
  try {
    xhr.open('GET', '/inkjet/status?t=' + Date.now(), true);
    xhr.timeout = 5000;
    xhr.onload = function () {
      if (xhr.status < 200 || xhr.status >= 300) {
        stop('No compatible host status endpoint. GitHub Pages cannot send raw ELF payloads to TCP 9021. No payload was sent.');
        return;
      }
      let state;
      try { state = JSON.parse(xhr.responseText); } catch (e) {
        stop('Host returned invalid status. No payload was sent.');
        return;
      }
      if (!state || typeof state.jailbroken !== 'boolean') {
        stop('No compatible Kraken host state. No payload was sent.');
        return;
      }
      if (state.hen_running || state.shellui || (state.hen_status &&
          (state.hen_status.state === 'live' || state.hen_status.state === 'done'))) {
        if (button) button.disabled = false;
        if (message) message.textContent = 'HEN appears active already. Return to Home and check the Toolbox; no second HEN was injected.';
        inkjetSetStatus('HEN already detected by host. No second injection.', 'ok');
        return;
      }
      if (!state.jailbroken) {
        stop('Host reports jailbreak not active. No payload was sent.');
        return;
      }
      if (state.hen_status && ['sent', 'booting', 'stalled'].includes(state.hen_status.state)) {
        stop('An earlier HEN attempt is not confirmed safe to repeat. No payload was sent. Restart before a new attempt.');
        return;
      }
      if (!window.confirm('A compatible Kraken host reports the jailbreak is active. Request HEN startup? This is experimental on PS5 14.00 and may crash the console.')) {
        if (button) button.disabled = false;
        if (message) message.textContent = 'Cancelled. No payload was sent.';
        inkjetSetStatus('HEN request cancelled.', '');
        return;
      }
      finished = true;
      if (button) button.disabled = false;
      if (message) message.textContent = 'Requesting HEN through the confirmed host bridge. Check Home/Toolbox for actual startup.';
      inkjet.jailbroken = true;
      inkjetLoadHenHost();
    };
    xhr.onerror = function () {
      stop('Static GitHub Pages cannot perform ELF injection. A compatible PS5-side host bridge is unavailable; no payload sent.');
    };
    xhr.ontimeout = function () { stop('Host status check timed out. No payload sent.'); };
    xhr.send();
  } catch (error) {
    stop('Host bridge check unavailable: ' + String(error && error.message || error));
  }
}

// Static GitHub Pages cannot speak raw TCP. Kraken probe757 may provide a
// localhost URL-fetch endpoint, but navigating there cannot confirm success.
// This is a tab-scoped accidental-double-injection guard, not console state.
const INKJET_STAGE_KEY = 'kraken-p757-stage-attempt-v2';
let inkjetStageFallback = null;
function inkjetReadStageLock() {
  if (inkjetStageFallback) return inkjetStageFallback;
  try { return window.sessionStorage.getItem(INKJET_STAGE_KEY); }
  catch (ignore_storage) { return null; }
}
function inkjetRememberStageLock(stage) {
  inkjetStageFallback = stage;
  try { window.sessionStorage.setItem(INKJET_STAGE_KEY, stage); }
  catch (ignore_storage) {}
}
function inkjetUpdateStageStatus() {
  const element = document.getElementById('existing-jb-stage-status');
  const stage = inkjetReadStageLock();
  if (element) element.textContent = stage
    ? (stage === 'kstuff P3'
        ? 'Kstuff was requested. If the PS5 confirmed success, continue with Step 2. Otherwise stop.'
        : 'HEN was requested. Check the Toolbox on PS5 Home; do not inject again this boot.')
    : 'No payload attempts recorded in this browser tab.';
}
function inkjetResetStageLock() {
  if (!window.confirm('Only reset after a full PS5 restart. This does not undo a payload injection. Was the PS5 fully restarted?')) return;
  inkjetStageFallback = null;
  try { window.sessionStorage.removeItem(INKJET_STAGE_KEY); }
  catch (ignore_storage) {}
  inkjetUpdateStageStatus();
  inkjetSetStatus('Browser attempt lock cleared. This does not verify PS5 state.', '');
}
function inkjetLocalPayloadStage(kind) {
  if (inkjet.running || inkjet.henBusy || inkjet.shelluiBusy) return;
  if (kind !== 'kstuff' && kind !== 'hen') return;
  const previousStage = inkjetReadStageLock();
  if (previousStage && !(previousStage === 'kstuff P3' && kind === 'hen')) {
    inkjetSetStatus('This stage was already requested, or HEN was already attempted. No duplicate injection allowed.', 'err');
    inkjetUpdateStageStatus();
    return;
  }
  const sources = {
    kstuff: 'https://raw.githubusercontent.com/MotoSquid/PS5-Kraken-Jailbreak/c61f6c5daa5bfc9ac80698b41afa15e2d5977fde/artifacts/kstuff/kstuff-ng-14.00-notf-fpkgp2-p3.elf',
    hen: new URL('/kraken/bootstrapper.elf', window.location.origin).href
  };
  const source = sources[kind];
  if (!source || !source.startsWith('https://')) {
    inkjetSetStatus('Payload source unavailable. Nothing sent.', 'err');
    return;
  }
  const name = kind === 'kstuff' ? 'kstuff P3' : 'AniketosHEN';
  const prompt = (kind === 'hen')
    ? 'Load AniketosHEN now? Only proceed if kstuff P3 has successfully initialized on this PS5 boot. Do not continue after an uncertain result or if HEN is already running.'
    : 'Load kstuff P3 now? Use only once on a fresh PS5 jailbreak, and do not repeat after an uncertain result.';
  if (!window.confirm(prompt)) return;
  // Mark *before* navigation: failure to render a page is not proof of failure.
  inkjetRememberStageLock(name);
  inkjetUpdateStageStatus();
  const target = 'http://127.0.0.1:9021/?uri=' + encodeURIComponent(source);
  inkjetSetStatus('Handoff requested for ' + name + '; startup is unverified.', 'busy');
  window.location.assign(target);
}

function inkjetInit() {
  window.addEventListener('pagehide', function () { inkjetReport('GUIDE_CLOSED', 'pagehide'); });
  window.addEventListener('beforeunload', function () { inkjetReport('GUIDE_CLOSED', 'beforeunload'); });
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') inkjetReport('GUIDE_AWAY', 'hidden');
  });
  inkjet.status = document.getElementById('status');
  inkjet.jailbreakBtn = document.getElementById('btn-jailbreak');
  inkjet.henBtn = document.getElementById('btn-hen');
  inkjet.payloads = document.getElementById('payloads');
  const existingBtn = document.getElementById('btn-existing-jb');
  const existingRecheck = document.getElementById('existing-jb-recheck');
  if (existingBtn) existingBtn.addEventListener('click', inkjetCheckExistingJailbreak);
  if (existingRecheck) existingRecheck.addEventListener('click', inkjetOpenExistingHenWebUi);
  const kstuffStage = document.getElementById('existing-jb-kstuff');
  const henStage = document.getElementById('existing-jb-hen');
  if (kstuffStage) kstuffStage.addEventListener('click', function () { inkjetLocalPayloadStage('kstuff'); });
  if (henStage) henStage.addEventListener('click', function () { inkjetLocalPayloadStage('hen'); });
  const resetStages = document.getElementById('existing-jb-clear');
  if (resetStages) resetStages.addEventListener('click', inkjetResetStageLock);
  inkjetUpdateStageStatus();
  if (inkjet.jailbreakBtn) inkjet.jailbreakBtn.addEventListener('click', inkjetStartJailbreak);
  if (inkjet.henBtn) inkjet.henBtn.addEventListener('click', inkjetLoadHen);
  inkjetRefreshState().then(() => {
    if (globalThis.AUTO_JAILBREAK === true && !inkjet.jailbroken) {
      setTimeout(inkjetStartJailbreak, 50);
    } else if (globalThis.HEN_AUTO_LOAD === true && inkjet.jailbroken && !inkjet.henBusy && !(inkjet.hostState && inkjet.hostState.shellui)) {
      setTimeout(inkjetLoadHen, 50);
    }
  });
  inkjet.stateTimer = setInterval(inkjetRefreshState, 4000);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', inkjetInit);
} else {
  inkjetInit();
}
//#endregion
