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
    this.exploitVerdict = null;
    this.lastStage = 'Preparing page';
    this.lastRound = -1;
    this.records = [];
    this.errors = [];
    this.warnings = [];
    this.resourceChecks = [];
    this.diag = Object.create(null);
    this.menu = 'unchecked';
    this.loading = false;
    // Device observations are user-reported; never classify as independent proof.
    this.observations = { tcp:'unknown', delivery:'unknown', toolbox:'unknown', notification:'unknown' };
    this.support = { importedLines:0, markers:Object.create(null), excerpts:[], warnings:[] };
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
    // The loader prefixes every unsuccessful userland verdict with [-].
    // Its INCONCLUSIVE_* codes mean a prerequisite could not be established,
    // not that the Debug Settings kernel payload was attempted and failed.
    match = line.match(/^\[-\]\s+verdict:\s*([A-Za-z][A-Za-z0-9_]*)(?:\|.*)?$/);
    if (match) {
      this.exploitVerdict = match[1];
      if (/^INCONCLUSIVE_/.test(this.exploitVerdict)) {
        this.lastStage = 'WebKit preparation ended inconclusive';
        unique(this.warnings, 'WebKit userland verdict: ' + this.exploitVerdict);
        return;
      }
    }
    if (/^\[-\]\s/.test(line) || /(?:\bSTAGE_(?:ERROR|FAIL)\b|\bPOC_ERR\b|\bINCONCLUSIVE_TIMEOUT\b|Failed to load script|Timeout loading script)/.test(line)) {
      unique(this.errors, line.slice(0, 220));
    }
    if (/^\[WARN\]|^\[WARNING\]/i.test(line)) unique(this.warnings, line.slice(0, 220));
  };
  Model.prototype.reportResource = function (path, ok, detail) {
    // Three states: true=reachable, false=failed, null=unverified.
    // A browser refusing HEAD does not prove a binary asset is missing.
    var item = { path: String(path), ok: ok === true ? true : ok === false ? false : null, detail: String(detail || '') };
    // A repeated audit replaces earlier results; a recovered 404 must not
    // remain a permanent error after the resource becomes available.
    for (var i=0;i<this.resourceChecks.length;i++) {
      if (this.resourceChecks[i].path===item.path) {
        this.resourceChecks[i]=item;
        break;
      }
    }
    if (i===this.resourceChecks.length) this.resourceChecks.push(item);
    var warning='Resource check failed: '+item.path;
    this.warnings=this.warnings.filter(function(w){return w!==warning;});
    if (item.ok === false) unique(this.warnings,warning);
    return item;
  };
  Model.prototype.setMenu = function (value) {
    if (value === 'yes' || value === 'no' || value === 'unchecked') this.menu = value;
  };
  Model.prototype.setObservation = function (key, value) {
    if (Object.prototype.hasOwnProperty.call(this.observations, key) &&
        (value === 'yes' || value === 'no' || value === 'unknown')) {
      this.observations[key] = value;
      if (key === 'toolbox') this.setMenu(value === 'unknown' ? 'unchecked' : value);
    }
  };
  // Import text only: PS5 GitHub Pages has no socket access, no authenticated
  // device connection, and cannot inspect the HEN runtime itself.
  Model.prototype.ingestSupportLog = function (input) {
    // Each paste represents one external evidence bundle. Replacing it instead
    // of accumulating markers prevents a new failed log inheriting a prior run's
    // successful Toolbox/startup markers.
    this.support = { importedLines:0, markers:Object.create(null), excerpts:[], warnings:[] };
    var raw = String(input || '').slice(0, 240000);
    var lines = raw.split(/\r?\n/).slice(0, 4000);
    var patterns = [
      ['util', /boot step:\s*util\b/i],
      ['daemon', /boot step:\s*daemon\b/i],
      ['toolbox_wait', /boot step:\s*toolbox wait\b/i],
      ['boot_done', /boot step:\s*done\b/i],
      ['daemon_online', /starting AniketosHEN \(0x1400\)/i],
      ['control_9048', /control_tcp:\s*listening on [^\s]*:9048\b/i],
      ['toolbox_online', /Toolbox online for SceShellUI/i],
      ['util_online', /starting AniketosHEN Utilities/i],
      ['shellui_attached', /\[remote\]\s*ShellUI attached/i],
      ['startup_thread', /StartUp thread created/i]
    ];
    var found = 0;
    for (var i=0;i<lines.length;i++) {
      var line = lines[i].slice(0, 800);
      if (!line) continue;
      this.support.importedLines++;
      for (var j=0;j<patterns.length;j++) {
        if (patterns[j][1].test(line)) {
          this.support.markers[patterns[j][0]] = true; found++;
          if (this.support.excerpts.length < 40) this.support.excerpts.push(line);
        }
      }
      if (/\b(?:util|daemon) ready timeout\b|\bready timeout\b/i.test(line)) {
        unique(this.support.warnings, 'Readiness timeout appears in imported log; the new source-rebuilt release normally reports none.');
        if (this.support.excerpts.length < 40) this.support.excerpts.push(line);
      }
      if (/\b(?:panic|fatal|bootstrapper failed|failed to spawn)\b/i.test(line)) {
        unique(this.support.warnings, 'A failure or crash marker appears in the imported log.');
        if (this.support.excerpts.length < 40) this.support.excerpts.push(line);
      }
    }
    return found;
  };
  // Explain the FIRST unsupported prerequisite without assuming later stages ran.
  // Source: post-run P722 snapshot (2.3), or limited fallback to older P722$.
  function analyzeEarlySetup(d, final, cond, finalSeen) {
    var scan=d['early scan'] || {}, pre=d['prerequisites'] || {}, early=d['early reason'] || {};
    var hasSnapshot=!!early.code, hasFinal=finalSeen && (final.ready==='0' || final.leak==='none');
    if (!hasSnapshot && !hasFinal && cond.fail!=='cond') return null;
    var code=early.code || (final.leak==='none' ? 'no-valid-tail-candidate' : 'setup-prerequisites-unmet');
    var names={
      'no-valid-tail-candidate':'No usable memory tail candidate was identified',
      'no-tail-selected':'A tail candidate was not selected',
      'table-page-not-selected':'No compatible table page was selected',
      'setup-incomplete':'Memory setup did not become ready',
      'read-safety-not-met':'Read safety could not be verified',
      'no-fd-candidates':'No file-descriptor candidates were available',
      'fd-probe-no-match':'No candidate file descriptor matched',
      'fd-range-insufficient':'The candidate file-descriptor range was insufficient',
      'table-capacity-insufficient':'The selected table had insufficient capacity',
      'snapshot-unavailable':'The post-run setup snapshot was unavailable',
      'setup-prerequisites-unmet':'Exploit setup prerequisites were not established'
    };
    // A successful/sufficiently progressed attempt can also produce this
    // snapshot. Only the problem codes above are treated as first blockers.
    if (!Object.prototype.hasOwnProperty.call(names,code)) return null;
    var tail=scan.leakCandidates;
    if (tail===undefined && final.leak==='none') tail='0';
    var tailMissing=code==='no-valid-tail-candidate' || code==='no-tail-selected' || tail==='0';
    var tableMissing=code==='table-page-not-selected';
    var notReady=pre.ready==='0' || final.ready==='0';
    var tailState=tailMissing?'unmet':scan.tailSelected==='yes'?'observed':'unknown';
    var tableState=tailMissing?'notReached':tableMissing?'unmet':scan.tableSelected==='yes'?'observed':'unknown';
    var readState=notReady?'notReached':pre.readSafe==='1'?'observed':pre.readSafe==='0'?'unmet':'unknown';
    var fdState=notReady?'notReached':pre.hit && pre.hit!=='-1' && pre.hit!=='?'?'observed':
      pre.hit==='-1'?'unmet':'unknown';
    var writeState=notReady?'notReached':'unknown';
    var stages=[
      {key:'tail',name:'Memory tail candidate',state:tailState},
      {key:'table',name:'Compatible table page',state:tableState},
      {key:'read',name:'Read safety',state:readState},
      {key:'fd',name:'File-descriptor match',state:fdState},
      {key:'write',name:'Kernel-write verification',state:writeState}
    ];
    return {
      code:code,firstBlocker:names[code],
      source:hasSnapshot?'post-run P722 snapshot':'limited P722 final marker (inferred)',
      details:[
        'Candidate tails: '+(tail===undefined?'not reported':tail),
        'Table selected: '+(scan.tableSelected||'unknown'),
        'Duplicate range: '+(scan.dupRange||'unknown'),
        'Candidate descriptors: '+(pre.fdCandidates||'unknown'),
        'Read safety: '+(notReady?'not reached':pre.readSafe==='1'?'reported yes':pre.readSafe==='0'?'reported no':'unknown')
      ],
      downstreamSkipped:notReady,stages:stages
    };
  }
  Model.prototype.get = function (now) {
    now = typeof now === 'number' ? now : Date.now();
    var elapsed = Math.max(0, now - this.startedAt);
    var idle = Math.max(0, now - this.lastActivity);
    var d = this.diag, final = d['setup'] || {}, kernel = d['kernel'] || {}, write = d['write checks'] || {}, cond = d['conditions'] || {}, local = d['local report'] || {};
    var finalSeen = local.final === 'yes';
    var fullRound = this.roundsDone >= this.roundsTotal;
    var complete = this.pid !== null;
    var writeProof = finalSeen && kernel.verifyOk === '1' && kernel.rootFinal === '1' && write.verifyOk === '1' && write.readMatch === '1';
    // A completed userland chain can still be awaiting payload verification.
    // Prolonged silence after PID is a diagnostic gap, not proof of failure.
    var stopped = idle >= 30000 && this.roundsDone > 0;
    var failFlag = cond.fail === 'cond' || (finalSeen && final.ready === '0') ||
      (finalSeen && kernel.verifyOk === '0') || (write.verifyOk === '0' && finalSeen);
    var terminalError = this.errors.length > 0;
    var userlandInconclusive = !!this.exploitVerdict && /^INCONCLUSIVE_/.test(this.exploitVerdict);
    var pointerRangeInconclusive = this.exploitVerdict === 'INCONCLUSIVE_THENABLE_TABLE_RANGE';
    var setupAnalysis = analyzeEarlySetup(d,final,cond,finalSeen);
    // Probe757 is an ELF loader, not the P722 Debug Settings write test.
    // No static web page can independently confirm the downstream TCP/HEN state.
    if (this.payload === 'payload.probe757.js') {
      var code757 = terminalError ? 'failed' : userlandInconclusive ? 'inconclusive' : complete ? 'partial' :
        stopped || idle >= 30000 ? 'inconclusive' : this.roundsDone ? 'running' : 'idle';
      var title757 = terminalError ? 'Failed · execution error' :
        userlandInconclusive ? 'Inconclusive · WebKit preparation' :
        complete ? 'Partial Completion · loader not verified' :
        code757 === 'inconclusive' ? 'Inconclusive · missing loader evidence' :
        this.roundsDone ? 'Executing probe757 · not verified' : 'Waiting for probe757 output';
      var ev757 = [], missing757 = [], causes757 = [], next757 = [];
      var external = this.support.markers, observed = this.observations;
      var stageEvidence = [
        { key:'userland', name:'Userland execution', state:complete?'observed':'unknown', source:'WebKit console' },
        { key:'tcp9021', name:'TCP 9021 availability', state:observed.tcp==='yes'?'reported':observed.tcp==='no'?'not-observed':'unknown', source:'User observation; browser cannot probe TCP' },
        { key:'delivery', name:'Source-rebuilt bootstrapper delivered', state:observed.delivery==='yes'?'reported':observed.delivery==='no'?'not-observed':'unknown', source:'User observation; GitHub Pages cannot send TCP' },
        { key:'bootstrapper', name:'Bootstrapper step sequence (util → daemon → toolbox wait → done)', state:external.util&&external.daemon&&external.toolbox_wait&&external.boot_done?'log-reported':'unknown', source:'Imported external bootstrapper log; unverified' },
        { key:'util', name:'HEN utility startup', state:external.util_online?'log-reported':'unknown', source:'Pasted external logs; unverified' },
        { key:'daemon', name:'HEN daemon ready', state:external.daemon_online?'log-reported':'unknown', source:'Pasted external logs; unverified' },
        { key:'toolbox', name:'Toolbox online in ShellUI logs', state:external.toolbox_online?'log-reported':'unknown', source:'Pasted external logs; unverified' },
        { key:'control9048', name:'Control listener 9048', state:external.control_9048?'log-reported':'unknown', source:'Pasted external logs; unverified' },
        { key:'screen', name:'Toolbox/Home overlay visible', state:this.menu==='yes'?'reported':this.menu==='no'?'not-observed':'unknown', source:'Direct user observation' }
      ];
      if (observed.tcp==='yes') ev757.push('User reports TCP 9021 reachable; not independently tested by this page');
      else if (observed.tcp==='no') causes757.push('User reports that TCP 9021 is not reachable');
      else missing757.push('TCP 9021 not checked outside this browser');
      if (observed.delivery==='yes') ev757.push('User reports source-rebuilt bootstrapper delivered');
      else if (observed.delivery==='no') causes757.push('User reports bootstrapper was not delivered');
      else missing757.push('No independent bootstrapper delivery confirmation');
      if (external.util && external.daemon && external.toolbox_wait && external.boot_done)
        ev757.push('Imported log contains bootstrapper util → daemon → toolbox wait → done markers (not independent proof of order or successful execution)');
      else missing757.push('Complete bootstrapper startup marker set missing from imported logs');
      if (external.daemon_online && external.util_online && external.toolbox_online && external.control_9048)
        ev757.push('Imported daemon/util logs contain HEN startup, Toolbox, and control-port markers (unverified imported evidence)');
      else missing757.push('Daemon, utility, Toolbox, and 9048 markers incomplete');
      for (var wi=0;wi<this.support.warnings.length;wi++) causes757.push(this.support.warnings[wi]);
      if (external.boot_done && (observed.delivery==='no' || observed.tcp==='no'))
        causes757.push('Imported boot log conflicts with reported missing delivery or loader availability');
      if (external.toolbox_online && this.menu==='no')
        causes757.push('Imported Toolbox-online log conflicts with the reported absent menu');
      var evidenceConflict = (external.toolbox_online && this.menu==='no') ||
        (external.boot_done && (observed.delivery==='no' || observed.tcp==='no'));
      if (evidenceConflict && code757!=='failed') {
        code757='inconclusive'; title757='Inconclusive · conflicting HEN observations';
      }
      // External logs and manual checkboxes may enrich a partial report only.
      // They must never overwrite a failed, running, or inconclusive verdict.
      if (code757==='partial' && !evidenceConflict && this.menu==='yes' &&
          external.toolbox_online && external.daemon_online && external.util_online)
        title757='Partial Completion · HEN activation reported (not independently verified)';
      if (this.roundsDone) ev757.push(this.roundsDone + '/' + this.roundsTotal + ' probe757 rounds observed');
      else missing757.push('No probe757 round output observed');
      if (complete) ev757.push('PID ' + this.pid + ' returned (userland only)');
      else missing757.push('Userland PID not reported');
      if (this.menu === 'yes') ev757.push('User reports AniketosHEN Toolbox visible, not independently verified');
      else if (this.menu === 'no') ev757.push('User reports Toolbox missing');
      else missing757.push('Toolbox has not been checked on the PS5');
      missing757.push('GitHub Pages cannot independently confirm TCP, payload transmission, or console runtime');
      if (observed.toolbox==='unknown' && this.menu==='unchecked') missing757.push('Home overlay and Toolbox not yet checked on-console');
      if (userlandInconclusive) {
        ev757.push('WebKit reported ' + this.exploitVerdict + '; no TCP or ELF loading was proven');
        causes757.push(pointerRangeInconclusive ? 'The early FontFace thenable stage read a candidate table pointer outside the expected address range.' : 'Early WebKit setup ended without verified userland access.');
        next757.unshift('Compare with the preserved classic launcher to check whether the dashboard layout affects early browser heap behavior.');
      }
      if (terminalError) causes757.push('Explicit execution error in console');
      if (stopped) causes757.push(complete ? 'No new launcher output after PID; TCP and HEN stages remain unverified.' : 'No launcher output for at least 30 seconds; execution may be stalled.');
      if (this.resourceChecks.some(function (r) { return r.ok === false; })) causes757.push('At least one local asset check failed');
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
        verifiedWrite:false,isLoader:true,stageEvidence:stageEvidence,
        support:{importedLines:this.support.importedLines,markers:Object.assign({},this.support.markers),
          excerpts:this.support.excerpts.slice(),warnings:this.support.warnings.slice()},
        observations:Object.assign({},this.observations),exploitVerdict:this.exploitVerdict };
    }
    var code = 'running', title = 'Executing · result not verified';
    // Do not report success when the kernel proof conflicts with any error,
    // failed prerequisite, or the user's observation of a missing menu.
    var conflict = (writeProof && (failFlag || terminalError || userlandInconclusive || this.menu === 'no')) ||
      (failFlag && this.menu === 'yes');
    if (conflict) { code = 'inconclusive'; title = 'Inconclusive · conflicting evidence'; }
    else if (userlandInconclusive && !terminalError && !failFlag) { code = 'inconclusive'; title = 'Inconclusive · WebKit preparation'; }
    else if (writeProof && this.menu === 'yes') { code = 'confirmed'; title = 'Confirmed Success'; }
    else if (failFlag || terminalError) { code = 'failed'; title = setupAnalysis && setupAnalysis.downstreamSkipped && !terminalError ? 'Failed · setup prerequisites unmet' : 'Failed · verification did not pass'; }
    else if (complete) { code = 'partial'; title = 'Partial Completion'; }
    else if (stopped) { code = 'inconclusive'; title = 'Inconclusive · no recent progress'; }
    else if (this.roundsDone === 0 && !this.loading && idle < 30000) { code = 'idle'; title = 'Waiting for execution'; }
    else if (this.roundsDone === 0 && idle >= 30000) { code = 'inconclusive'; title = 'Inconclusive · no execution evidence'; }
    var evidence = [], missing = [], causes = [], next = [];
    if (userlandInconclusive) {
      evidence.push('WebKit returned ' + this.exploitVerdict + ' before successful userland execution');
      causes.push(pointerRangeInconclusive ? 'The FontFace thenable stage found a candidate table pointer outside the expected range (0x1000000000–0x1002000000); its exact underlying cause is unknown.' : 'WebKit preparation ended inconclusive before the kernel payload could be verified.');
      next.push('Compare with the preserved classic launcher (classic.html) to isolate potential dashboard layout/timing effects.');
      next.push('Check whether the early WebKit verdict repeats; do not infer an exploit or firmware failure from one attempt.');
    }
    if (setupAnalysis) {
      evidence.push('First unsupported prerequisite: '+setupAnalysis.firstBlocker+' ('+setupAnalysis.source+')');
      if (setupAnalysis.downstreamSkipped) missing.push('Kernel-write stage not reached; verification flags are defaults, not a completed write test');
    }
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
      if (setupAnalysis) {
        causes.unshift('First observed blocker: '+setupAnalysis.firstBlocker+'.');
        if (setupAnalysis.downstreamSkipped) causes.push('Later file-descriptor and kernel-write stages were skipped because setup did not become ready; their missing matches are not independent failures.');
        next.unshift('Review the early scan, prerequisite counts and the first blocker before attempting exploit changes.');
      } else if (final.ready === '0' || cond.fail === 'cond') causes.push('Exploit prerequisites or memory-reuse conditions were not met.');
      if ((write.verifyOk === '0' || (finalSeen && kernel.verifyOk === '0')) && !(setupAnalysis && setupAnalysis.downstreamSkipped)) causes.push('Final kernel-write verification did not pass.');
      if (!finalSeen && complete) causes.push('Userland returned but no complete payload verification was captured.');
      if (this.errors.length) causes.push('The page reported an explicit JavaScript or execution error.');
      if (this.menu === 'no') causes.push('Debug Settings was not visible after the attempt.');
      if (this.observations.notification === 'no') evidence.push('User reports no notification; this alone does not prove failure.');
      if (conflict) causes.push('Payload verification conflicts with another result or reported device state; do not assume success.');
      if (stopped) causes.push(complete && !finalSeen ? 'No further output after PID; final payload verification remains absent.' : 'No recent log activity; the stage may be stalled.');
      if (!causes.length) causes.push('The available evidence does not establish a Debug Settings unlock.');
      next.push('Review the P722-DIAG section and the first error or warning, if any.');
      next.push('If the page reported PID only, do not treat it as a successful kernel exploit.');
      if (this.menu === 'unchecked') next.push('Check Settings for ★Debug Settings without restarting, then record the result.');
      if (this.resourceChecks.some(function (r) { return r.ok === false; })) next.push('Fix unavailable assets or incorrect GitHub Pages paths before another attempt.');
    }
    return {
      code: code, title: title, elapsedMs: elapsed, idleMs: idle, roundsDone: this.roundsDone,
      roundsTotal: this.roundsTotal, pid: this.pid, attempt: this.attempt, startedAt: this.startedAt,
      stage: this.lastStage, menu: this.menu, firmware: this.firmware, payload: this.payload,
      evidence: evidence, missing: missing, causes: causes, next: next,
      errors: this.errors.slice(), warnings: this.warnings.slice(), diagnostics: this.diag,
      resources: this.resourceChecks.slice(), records: this.records.slice(), finalSeen: finalSeen,
      verifiedWrite: writeProof,observations:Object.assign({},this.observations),
      exploitVerdict:this.exploitVerdict,setupAnalysis:setupAnalysis
    };
  };
  return { Model: Model, parseFields: parseFields, DEFAULT_ROUNDS: DEFAULT_ROUNDS, VERSION: '2.3.0' };
};
  var api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.MotoSquidDiagnostics = api;
})(typeof window !== 'undefined' ? window : null);
