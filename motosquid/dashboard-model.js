/* MotoSquid 2.0 – evidence-first diagnostic state model; no external dependencies. */
(function (root) {
  'use strict';
  var factory = function buildModel() {
  'use strict';
  var DEFAULT_ROUNDS = 90;
  var LOG_LIMIT = 1600;
  function parseFields(text) {
    var result = Object.create(null);
    var re = /(?:^|\s)([A-Za-z][A-Za-z0-9_]*)=([^\s]+)/g;
    var match;
    while ((match = re.exec(text))) result[match[1]] = match[2];
    return result;
  }
  function unique(list, item) {
    if (list.indexOf(item) < 0) list.push(item);
  }
  function Model(opts) {
    opts = opts || {};
    this.startedAt = typeof opts.startedAt === 'number' ? opts.startedAt : Date.now();
    this.lastActivity = this.startedAt;
    this.attempt = opts.attempt > 0 ? opts.attempt : 1;
    this.payload = String(opts.payload || 'payload.probe722.js');
    this.firmware = String(opts.firmware || '14.00');
    this.roundsTotal = opts.roundsTotal || DEFAULT_ROUNDS;
    this.roundsDone = 0;
    this.pid = null;
    this.lastStage = 'Preparing page';
    this.lastRound = -1;
    this.records = [];
    this.errors = [];
    this.warnings = [];
    this.resourceChecks = [];
    this.diag = Object.create(null);
    this.menu = 'unchecked';
    this.loading = false;
  }
  Model.prototype.ingest = function (value, at) {
    var lines = String(value || '').split(/\r?\n/);
    for (var i = 0; i < lines.length; i++) this.ingestLine(lines[i], at);
  };
  Model.prototype.ingestLine = function (value, at) {
    var line = String(value || '').trim();
    if (!line) return;
    var now = typeof at === 'number' ? at : Date.now();
    this.lastActivity = now;
    this.records.push({ time: now, line: line.slice(0, 1400) });
    if (this.records.length > LOG_LIMIT) this.records.shift();
    var match = line.match(/^\[POC\]\s+round=(\d+)\b/);
    if (match) {
      var round = Number(match[1]);
      if (round >= 0 && round <= 4096) {
        this.lastRound = Math.max(this.lastRound, round);
        this.roundsDone = Math.max(this.roundsDone, round + 1);
        this.lastStage = 'Executing payload rounds';
      }
    }
    match = line.match(/^\[\+\]\s+pid\s*=\s*(\d+)\b/);
    if (match) {
      this.pid = Number(match[1]);
      this.lastStage = 'Userland chain returned';
    }
    match = line.match(/^\[P722-DIAG\]\s+([^:]+):\s*(.*)$/);
    if (match) {
      var section = match[1].trim().toLowerCase();
      this.diag[section] = parseFields(match[2]);
      if (section === 'write checks' || section === 'kernel') this.lastStage = 'Reviewing verification evidence';
    }
    if (/^\[-\]\s/.test(line) || /(?:STAGE_STOP|STAGE_BOOT|POC_SCRIPT_LOAD|POC_ERR\b|INCONCLUSIVE_TIMEOUT|Failed to load script|Timeout loading script)/.test(line)) {
      unique(this.errors, line.slice(0, 220));
    }
    if (/^\[WARN\]|^\[WARNING\]/i.test(line)) unique(this.warnings, line.slice(0, 220));
  };
  Model.prototype.reportResource = function (path, ok, detail) {
    var item = { path: String(path), ok: ok === true, detail: String(detail || '') };
    this.resourceChecks.push(item);
    if (!item.ok) unique(this.warnings, 'Resource check failed: ' + item.path);
    return item;
  };
  Model.prototype.setMenu = function (value) {
    if (value === 'yes' || value === 'no' || value === 'unchecked') this.menu = value;
  };
  Model.prototype.get = function (now) {
    now = typeof now === 'number' ? now : Date.now();
    var elapsed = Math.max(0, now - this.startedAt);
    var idle = Math.max(0, now - this.lastActivity);
    var d = this.diag, final = d['setup'] || {}, kernel = d['kernel'] || {}, write = d['write checks'] || {}, cond = d['conditions'] || {}, local = d['local report'] || {};
    var finalSeen = local.final === 'yes';
    var fullRound = this.roundsDone >= this.roundsTotal;
    var complete = this.pid !== null;
    var writeProof = finalSeen && kernel.verifyOk === '1' && kernel.rootFinal === '1' && write.verifyOk === '1' && write.readMatch === '1';
    var stopped = idle >= 30000 && !complete && this.roundsDone > 0;
    var failFlag = cond.fail === 'cond' || (finalSeen && final.ready === '0') ||
      (finalSeen && kernel.verifyOk === '0') || (write.verifyOk === '0' && finalSeen);
    var terminalError = this.errors.length > 0;
    // Probe757 is an ELF loader, not the P722 Debug Settings write test.
    // No static web page can independently confirm the downstream TCP/HEN state.
    if (this.payload === 'payload.probe757.js') {
      var code757 = terminalError ? 'failed' : complete ? 'partial' :
        stopped || idle >= 30000 ? 'inconclusive' : this.roundsDone ? 'running' : 'idle';
      var title757 = terminalError ? 'Failed · execution error' :
        complete ? 'Partial Completion · loader not verified' :
        code757 === 'inconclusive' ? 'Inconclusive · missing loader evidence' :
        this.roundsDone ? 'Executing probe757 · not verified' : 'Waiting for probe757 output';
      var ev757 = [], missing757 = [], causes757 = [], next757 = [];
      if (this.roundsDone) ev757.push(this.roundsDone + '/' + this.roundsTotal + ' probe757 rounds observed');
      else missing757.push('No probe757 round output observed');
      if (complete) ev757.push('PID ' + this.pid + ' returned (userland only)');
      else missing757.push('Userland PID not reported');
      if (this.menu === 'yes') ev757.push('User reports AniketosHEN Toolbox visible, not independently verified');
      else if (this.menu === 'no') ev757.push('User reports Toolbox missing');
      else missing757.push('Toolbox has not been checked on the PS5');
      missing757.push('TCP 9021 listener not verified by browser');
      missing757.push('Source-rebuilt bootstrapper delivery, daemon and util logs not observed');
      missing757.push('Home overlay and TCP 9048 not verified by browser');
      if (terminalError) causes757.push('Explicit execution error in console');
      if (stopped) causes757.push('No new execution output for 30 seconds');
      if (this.resourceChecks.some(function (r) { return !r.ok; })) causes757.push('At least one local asset check failed');
      if (!causes757.length) causes757.push('Browser output does not establish HEN runtime status');
      next757.push('Check the first console error and run-stage output; PID is not loader or HEN proof.');
      next757.push('A separate compatible TCP client is required to send the official bootstrapper.elf over port 9021.');
      next757.push('Verify Toolbox/Home overlay directly on the PS5 and distinguish this observation from automated testing.');
      return { code:code757,title:title757,elapsedMs:elapsed,idleMs:idle,roundsDone:this.roundsDone,
        roundsTotal:this.roundsTotal,pid:this.pid,attempt:this.attempt,startedAt:this.startedAt,
        stage:this.lastStage,menu:this.menu,firmware:this.firmware,payload:this.payload,
        evidence:ev757,missing:missing757,causes:causes757,next:next757,
        errors:this.errors.slice(),warnings:this.warnings.slice(),diagnostics:this.diag,
        resources:this.resourceChecks.slice(),records:this.records.slice(),finalSeen:false,
        verifiedWrite:false,isLoader:true };
    }
    var code = 'running', title = 'Executing · result not verified';
    // Do not report success when the kernel proof conflicts with any error,
    // failed prerequisite, or the user's observation of a missing menu.
    var conflict = (writeProof && (failFlag || terminalError || this.menu === 'no')) ||
      (failFlag && this.menu === 'yes');
    if (conflict) { code = 'inconclusive'; title = 'Inconclusive · conflicting evidence'; }
    else if (writeProof && this.menu === 'yes') { code = 'confirmed'; title = 'Confirmed Success'; }
    else if (failFlag || terminalError) { code = 'failed'; title = 'Failed · verification did not pass'; }
    else if (complete) { code = 'partial'; title = 'Partial Completion'; }
    else if (stopped) { code = 'inconclusive'; title = 'Inconclusive · no recent progress'; }
    else if (this.roundsDone === 0 && !this.loading && idle < 30000) { code = 'idle'; title = 'Waiting for execution'; }
    else if (this.roundsDone === 0 && idle >= 30000) { code = 'inconclusive'; title = 'Inconclusive · no execution evidence'; }
    var evidence = [], missing = [], causes = [], next = [];
    if (this.roundsDone) evidence.push(this.roundsDone + '/' + this.roundsTotal + ' payload rounds observed');
    else missing.push('No payload round observed');
    if (complete) evidence.push('PID ' + this.pid + ' reported (userland liveness only)');
    else missing.push('No PID result observed');
    if (finalSeen) evidence.push('Final P722 diagnostic marker observed');
    else missing.push('Final P722 diagnostic marker missing');
    if (writeProof) evidence.push('Kernel write verification markers report success');
    else missing.push('Kernel write not fully verified');
    if (this.menu === 'yes') evidence.push('User reports Debug Settings visible');
    else if (this.menu === 'no') evidence.push('User reports Debug Settings absent');
    else missing.push('Debug Settings menu not checked');
    if (code === 'confirmed') {
      next.push('Evidence supports success for this attempt; inspect the menu without rebooting.');
    } else {
      if (!fullRound && this.roundsDone) causes.push('Execution may have stopped before the last expected round.');
      if (final.ready === '0' || cond.fail === 'cond') causes.push('Exploit prerequisites or memory-reuse conditions were not met.');
      if (write.verifyOk === '0' || (finalSeen && kernel.verifyOk === '0')) causes.push('Final kernel-write verification did not pass.');
      if (!finalSeen && complete) causes.push('Userland returned but no complete payload verification was captured.');
      if (this.errors.length) causes.push('The page reported an explicit JavaScript or execution error.');
      if (this.menu === 'no') causes.push('Debug Settings was not visible after the attempt.');
      if (conflict) causes.push('Payload verification conflicts with another result or reported device state; do not assume success.');
      if (stopped) causes.push('No recent log activity; the stage may be stalled.');
      if (!causes.length) causes.push('The available evidence does not establish a Debug Settings unlock.');
      next.push('Review the P722-DIAG section and the first error or warning, if any.');
      next.push('If the page reported PID only, do not treat it as a successful kernel exploit.');
      if (this.menu === 'unchecked') next.push('Check Settings for ★Debug Settings without restarting, then record the result.');
      if (this.resourceChecks.some(function (r) { return !r.ok; })) next.push('Fix unavailable assets or incorrect GitHub Pages paths before another attempt.');
    }
    return {
      code: code, title: title, elapsedMs: elapsed, idleMs: idle, roundsDone: this.roundsDone,
      roundsTotal: this.roundsTotal, pid: this.pid, attempt: this.attempt, startedAt: this.startedAt,
      stage: this.lastStage, menu: this.menu, firmware: this.firmware, payload: this.payload,
      evidence: evidence, missing: missing, causes: causes, next: next,
      errors: this.errors.slice(), warnings: this.warnings.slice(), diagnostics: this.diag,
      resources: this.resourceChecks.slice(), records: this.records.slice(), finalSeen: finalSeen,
      verifiedWrite: writeProof
    };
  };
  return { Model: Model, parseFields: parseFields, DEFAULT_ROUNDS: DEFAULT_ROUNDS, VERSION: '2.1.0' };
};
  var api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.MotoSquidDiagnostics = api;
})(typeof window !== 'undefined' ? window : null);
