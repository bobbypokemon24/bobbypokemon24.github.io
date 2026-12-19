/* MotoSquid 2.0 UI. Read-only observer of the existing exploit console. */
(function (w, d) {
  'use strict';
  var Engine = w.MotoSquidDiagnostics;
  if (!Engine) return;
  var m, consoleNode, observer, pending = '', refreshTimer = 0;
  var assets = ['src/main.js','src/core.js','src/firmware/offsets/14.00.js',
    'src/firmware/calibration/14.00.js','src/firmware/impl.js','src/webkit/arw.js',
    'src/native/boot.js','src/native/rop.js','src/native/call.js','src/native/arena.js',
    'src/userland.js','src/poc/payload.probe722.js','dashboard-model.js','dashboard.js','dashboard.css',
    'index.html','hen.html','classic.html','aniketoshen-release-manifest.json','ANIKETOSHEN-UPDATE.md'];
  function el(id) { return d.getElementById(id); }
  function put(id, value) { var n=el(id); if(n){var v=String(value);if(n.textContent!==v)n.textContent=v;} }
  function time(ms) { var s=Math.floor(Math.max(0,ms)/1000);return Math.floor(s/60)+'m '+('0'+(s%60)).slice(-2)+'s'; }
  function stamp(ms) { try{return new Date(ms).toLocaleTimeString();}catch(_){return '-';} }
  function showList(id, entries, fallback) {
    var holder=el(id), values=entries && entries.length ? entries : [fallback];
    if(!holder)return;
    var signature=values.join('\n');
    if(holder._msPreviousList===signature)return;
    holder._msPreviousList=signature;
    while(holder.firstChild)holder.removeChild(holder.firstChild);
    for(var i=0;i<values.length;i++){var li=d.createElement('li');li.textContent=values[i];holder.appendChild(li);}
  }
  function stages(r){
    var data=r.isLoader?[
      ['Page loaded',true],['Loader round output observed',r.roundsDone>0],
      ['Expected rounds complete',r.roundsDone>=r.roundsTotal],
      ['Userland PID returned',r.pid!==null],
      ['TCP 9021 reported reachable',r.observations && r.observations.tcp==='yes'],
      ['Source-rebuilt payload delivered (reported)',r.observations && r.observations.delivery==='yes'],
      ['Toolbox reported visible',r.menu==='yes']
    ]:[
      ['Page loaded',true],['Payload output observed',r.roundsDone>0],
      ['Expected rounds complete',r.roundsDone>=r.roundsTotal],
      ['Userland PID returned',r.pid!==null],
      ['Final P722 marker available',r.finalSeen],
      ['Kernel write verified by payload',r.verifiedWrite],
      ['Debug Settings confirmed',r.verifiedWrite && r.menu==='yes']
    ], holder=el('ms-stages');
    if(!holder)return;
    var sig=data.map(function(entry){return entry[0]+':' +(entry[1]?'1':'0');}).join('|');
    if(holder._msLastStages===sig)return;
    holder._msLastStages=sig;
    while(holder.firstChild)holder.removeChild(holder.firstChild);
    for(var i=0;i<data.length;i++){
      var li=d.createElement('li'),mark=d.createElement('span');
      mark.className='stage-icon '+(data[i][1]?'yes':'wait');
      mark.textContent=data[i][1]?'✓':'·';
      li.appendChild(mark);li.appendChild(d.createTextNode(data[i][0]));holder.appendChild(li);
    }
  }
  function renderEvidenceStages(r) {
    var holder=el('ms-hen-stages');
    if(!holder || !r.stageEvidence)return;
    var signature=r.stageEvidence.map(function(x){return x.key+':'+x.state;}).join('|');
    if(holder.getAttribute && holder.getAttribute('data-signature')===signature)return;
    while(holder.firstChild)holder.removeChild(holder.firstChild);
    for(var i=0;i<r.stageEvidence.length;i++) {
      var entry=r.stageEvidence[i],item=d.createElement('li'),mark=d.createElement('span');
      mark.className='stage-icon '+(entry.state==='observed'?'yes':entry.state==='reported'||entry.state==='log-reported'?'reported':entry.state==='not-observed'?'no':'wait');
      mark.textContent=entry.state==='unknown'?'·':entry.state==='not-observed'?'×':'✓';
      item.appendChild(mark);
      var label=d.createElement('span');
      label.textContent=entry.name+' · '+entry.state+' · '+entry.source;
      item.appendChild(label);holder.appendChild(item);
    }
    if(holder.setAttribute)holder.setAttribute('data-signature',signature);
  }
  function updateObservationButtons(r) {
    if(typeof d.querySelectorAll!=='function')return;
    var choices=d.querySelectorAll('[data-ms-observation]');
    for(var i=0;i<choices.length;i++) {
      var button=choices[i],key=button.getAttribute('data-ms-observation');
      button.setAttribute('aria-pressed',String(!!r.observations && r.observations[key]===button.getAttribute('data-value')));
    }
  }
  function importSupportLog(){
    var input=el('ms-hen-log');
    if(!input || !m || typeof m.ingestSupportLog!=='function')return;
    if(!String(input.value||'').trim()) {
      put('ms-import-result','Paste external logs before analyzing.');return;
    }
    var count=m.ingestSupportLog(input.value);
    put('ms-import-result','Parsed '+m.support.importedLines+' pasted lines; '+count+' stage markers. Imported text, not independent device verification.');
    render();
  }
  function render(){
    if(!m)return;
    var declared=Number(w.POC_ROUNDS);
    if(isFinite(declared)&&declared>0&&declared<=4096)m.roundsTotal=declared;
    var r=m.get(),pct=Math.min(100,Math.round(r.roundsDone/r.roundsTotal*100));
    var status=el('ms-status-panel');
    if(status)status.setAttribute('data-state',r.code);
    put('ms-status',r.title);
    put('ms-status-desc',r.isLoader?'Userland is not HEN. Separate TCP, bootstrapper, daemon, and Toolbox evidence must be reported or imported; static hosting cannot confirm these remotely.' :r.code==='confirmed'?'Payload proof and visible Debug Settings are both reported.'
      :r.code==='failed'?'An error or failed payload verification was recorded.'
      :r.code==='partial'?'Userland executed, but Debug Settings unlock is not confirmed.'
      :r.code==='inconclusive'?'Evidence is missing, stale, or contradictory.'
      :'Waiting for measurable execution evidence.');
    put('ms-elapsed',time(r.elapsedMs));put('ms-last',r.records.length?stamp(r.records[r.records.length-1].time):'No output');
    put('ms-start',stamp(r.startedAt));put('ms-attempt',r.attempt);put('ms-pid',r.pid===null?'—':r.pid);
    put('ms-rounds',r.roundsDone+' / '+r.roundsTotal);put('ms-stage',r.stage);
    put('ms-progress-label',pct+'% of expected rounds · not success probability');
    put('ms-activity',r.idleMs>30000?'No new log for '+time(r.idleMs):'Last activity '+time(r.idleMs)+' ago');
    put('ms-log-count',r.records.length+' parsed log entries');
    var bar=el('ms-bar');if(bar){bar.style.width=pct+'%';bar.setAttribute('aria-valuenow',String(pct));}
    stages(r);
    renderEvidenceStages(r);
    updateObservationButtons(r);
    showList('ms-evidence',r.evidence,'No execution evidence recorded yet.');
    showList('ms-missing',r.missing,'No missing evidence noted.');
    showList('ms-causes',r.causes,'No cause established yet.');
    showList('ms-next',r.next,'Review the log and check the device.');
    showList('ms-warnings',r.warnings,'No warnings recorded.');
    showList('ms-errors',r.errors,'No explicit errors recorded.');
    var checks=[];for(var i=0;i<r.resources.length;i++){
      var x=r.resources[i];checks.push((x.ok===true?'PASS ':x.ok===false?'FAIL ':'UNKNOWN ')+x.path+(x.detail?' · '+x.detail:''));
    }
    showList('ms-resources',checks,'Not checked; select Audit Files after execution.');
    put('ms-resource-count',checks.length?r.resources.filter(function(x){return x.ok===true;}).length+'/'+checks.length+' reachable · '+r.resources.filter(function(x){return x.ok===null;}).length+' unknown':'Not audited');
    ['yes','no','unchecked'].forEach(function(value){var n=el('ms-menu-'+value);if(n)n.setAttribute('aria-pressed',String(r.menu===value));});
  }
  function queueRender(){
    if(refreshTimer)return;
    refreshTimer=w.setTimeout(function(){refreshTimer=0;render();},400);
  }
  function ingest(piece){
    pending+=String(piece||'');
    var lines=pending.split(/\r?\n/);pending=lines.pop()||'';
    if(pending.length>2000){m.ingestLine(pending);pending='';}
    for(var i=0;i<lines.length;i++)m.ingestLine(lines[i]);
    queueRender();
  }
  function observeLog(){
    consoleNode=el('console');if(!consoleNode)return;
    if(consoleNode.textContent)ingest(consoleNode.textContent+'\n');
    if(typeof w.MutationObserver==='function'){
      observer=new w.MutationObserver(function(mutations){
        for(var i=0;i<mutations.length;i++)for(var j=0;j<mutations[i].addedNodes.length;j++)
          ingest(mutations[i].addedNodes[j].textContent||'');
      });
      observer.observe(consoleNode,{childList:true});
    }else{
      var n=consoleNode.textContent.length;
      w.setInterval(function(){
        var current=consoleNode.textContent;
        if(current.length<n)n=0;
        if(current.length>n)ingest(current.slice(n));
        n=current.length;
      },800);
    }
  }
  function makeReport(){
    var r=m.get(),out=[
      'MOTOSQUID · DIAGNOSTIC REPORT '+Engine.VERSION,'Generated '+new Date().toISOString(),
      'Target (user-specified): PS5 Slim / firmware '+r.firmware,
      'Payload '+r.payload,'Result: '+r.title+' ('+r.code+')',
      'Attempt '+r.attempt,'Started '+new Date(r.startedAt).toISOString(),
      'Elapsed '+time(r.elapsedMs),'Rounds '+r.roundsDone+'/'+r.roundsTotal,
      'PID: '+(r.pid===null?'unavailable':r.pid+' (userland only)'),
      (r.isLoader?'AniketosHEN Toolbox visible (user report): ':'Debug Settings visible (user report): ')+r.menu,
      (r.isLoader?'TCP 9021 listener: unverified by web page':'Final payload marker: '+(r.finalSeen?'yes':'no')),
      (r.isLoader?'AniketosHEN runtime: unverified by web page':'Kernel write proof: '+(r.verifiedWrite?'payload reports verified':'unverified')),
      '','EVIDENCE',r.evidence.join('\n'),'','UNVERIFIED',r.missing.join('\n'),
      '','POSSIBLE CAUSES',r.causes.join('\n'),'','NEXT STEPS',r.next.join('\n'),
      '','ERRORS',r.errors.join('\n'),'','WARNINGS',r.warnings.join('\n'),
      '','RESOURCE AUDIT'
    ];
    for(var i=0;i<r.resources.length;i++)out.push((r.resources[i].ok?'PASS ':'FAIL ')+r.resources[i].path+' '+r.resources[i].detail);
    if(r.isLoader){
      var external=r.observations||{},stages=r.stageEvidence||[],support=r.support||{};
      out.push('','EXTERNAL HEN EVIDENCE - ALL USER-REPORTED OR IMPORTED, NOT INDEPENDENTLY VERIFIED');
      out.push('TCP 9021: '+(external.tcp||'unknown'),
        'Bootstrapper delivery: '+(external.delivery||'unknown'),
        'Toolbox observation: '+r.menu);
      for(var k=0;k<stages.length;k++)out.push(stages[k].name+': '+stages[k].state+' ('+stages[k].source+')');
      out.push('Imported external lines: '+(support.importedLines||0),
        'Recognized markers: '+Object.keys(support.markers||{}).join(', '));
      if(support.excerpts && support.excerpts.length)out.push('Imported excerpts:\n'+support.excerpts.join('\n'));
      if(support.warnings && support.warnings.length)out.push('Imported warning markers:\n'+support.warnings.join('\n'));
    }
    out.push('','PAYLOAD DIAGNOSTICS');
    for(var tag in r.diagnostics)if(Object.prototype.hasOwnProperty.call(r.diagnostics,tag))out.push(tag+': '+JSON.stringify(r.diagnostics[tag]));
    out.push('','RAW TECHNICAL LOG',consoleNode?consoleNode.textContent:r.records.map(function(x){return x.line;}).join('\n'));
    return out.join('\n');
  }
  function textFallback(content){
    var area=el('ms-report-text'),section=el('ms-report-fallback');
    if(area){area.value=content;try{area.focus();area.select();}catch(_){}}
    if(section)section.open=true;
    put('ms-action-message','Use the text box below to select or copy your report.');
  }
  function copy(){
    var report=makeReport();
    if(w.navigator.clipboard&&w.navigator.clipboard.writeText)
      w.navigator.clipboard.writeText(report).then(function(){put('ms-action-message','Copied diagnostics.');},function(){textFallback(report);});
    else{
      textFallback(report);
      try{if(d.execCommand&&d.execCommand('copy'))put('ms-action-message','Copied diagnostics.');}catch(_){}
    }
  }
  function exportReport(){
    var report=makeReport();
    try{
      var blob=new w.Blob([report],{type:'text/plain;charset=utf-8'}),url=w.URL.createObjectURL(blob),a=d.createElement('a');
      a.href=url;a.download='MotoSquid-'+new Date().toISOString().replace(/[:.]/g,'-')+'.txt';
      d.body.appendChild(a);a.click();a.remove();
      w.setTimeout(function(){w.URL.revokeObjectURL(url);},4000);
      put('ms-action-message','Report download requested; the PS5 browser may require manual copy.');
    }catch(_){textFallback(report);}
  }
  function audit(){
    if(!w.fetch){m.reportResource('fetch API',false,'Not available');render();return;}
    put('ms-action-message','Checking local assets (not rerunning the exploit)…');
    var selected=assets.map(function(name){return name==='src/poc/payload.probe722.js'&&w.POC_SCRIPT==='payload.probe757.js'?'src/poc/payload.probe757.js':name;});
    if(w.POC_SCRIPT==='payload.probe757.js')selected.push('src/poc/probe757_payload.elf');
    var index=0, timedOut=0;
    // HEAD avoids downloading large executables. Each request is bounded:
    // a PS5 browser connection stall must never freeze the rest of the audit.
    function boundedFetch(url,options){
      return new Promise(function(resolve){
        var settled=false, handle=w.setTimeout(function(){
          if(settled)return;
          settled=true;timedOut++;
          resolve({ok:null,detail:'Request timeout (8s): availability unknown'});
        },8000);
        function done(value){
          if(settled)return;
          settled=true;
          if(typeof w.clearTimeout==='function')w.clearTimeout(handle);
          resolve(value);
        }
        try {
          w.fetch(url,options).then(function(r){done({response:r});},function(e){
            done({ok:null,detail:'Network error (availability unknown): '+String(e&&e.message||e).slice(0,70)});
          });
        }catch(e){done({ok:null,detail:'Unsupported request (availability unknown): '+String(e&&e.message||e).slice(0,70)});}
      });
    }
    function checkPath(name){
      var url=name+'?audit='+Date.now();
      return boundedFetch(url,{method:'HEAD',cache:'no-store'}).then(function(result){
        if(!result.response)return result;
        var r=result.response;
        if(r.status===405 || r.status===501){
          // Never GET a large ELF just because HEAD was rejected.
          if(/\.elf(?:$|\?)/i.test(name))return {ok:null,detail:'HEAD unavailable; ELF not downloaded'};
          return boundedFetch(url,{method:'GET',cache:'no-store'}).then(function(value){
            if(!value.response)return value;
            return {ok:value.response.ok===true,detail:'GET HTTP '+value.response.status+' (availability only)'};
          });
        }
        return {ok:r.ok===true,detail:'HEAD HTTP '+r.status+' (availability only)'};
      });
    }
    function next(){
      if(index===selected.length){
        put('ms-action-message','Checked '+selected.length+' static paths ('+timedOut+' timed out). File integrity and console runtime are not verified.');
        render();return;
      }
      var name=selected[index++];
      checkPath(name).then(function(result){
        m.reportResource(name,result.ok,result.detail);render();next();
      },function(e){
        m.reportResource(name,null,'Unexpected audit error: '+String(e&&e.message||e).slice(0,70));
        render();next();
      });
    }
    next();
  }
  function init(){
    var attempt=1;
    try{attempt=Number(w.sessionStorage.getItem('ms-attempt')||0)+1;w.sessionStorage.setItem('ms-attempt',String(attempt));}catch(_){}
    // The same UI is reused by the dedicated 90-round Debug Settings page and
    // the optional 144-round ELF research page. Never label both as probe722.
    var payload = typeof w.POC_SCRIPT === 'string' && /^payload[.]probe[0-9]+[.]js$/.test(w.POC_SCRIPT)
      ? w.POC_SCRIPT : 'payload.probe722.js';
    var declaredRounds=Number(w.POC_ROUNDS);
    var rounds=isFinite(declaredRounds)&&declaredRounds>0&&declaredRounds<=4096?declaredRounds:payload === 'payload.probe757.js' ? 144 : 90;
    m=new Engine.Model({attempt:attempt,firmware:'14.00',payload:payload,roundsTotal:rounds});
    w.MotoSquidDashboard={model:m,report:makeReport,refresh:render};
    observeLog();
    [['ms-copy',copy],['ms-export',exportReport],['ms-audit',audit],['ms-import-log',importSupportLog]].forEach(function(pair){
      var n=el(pair[0]);if(n)n.addEventListener('click',pair[1],false);
    });
    ['yes','no','unchecked'].forEach(function(value){
      var n=el('ms-menu-'+value);if(n)n.addEventListener('click',function(){if(m.payload==='payload.probe757.js')m.setObservation('toolbox',value==='unchecked'?'unknown':value);else m.setMenu(value);render();},false);
    });
    if(typeof d.querySelectorAll==='function') {
      var choices=d.querySelectorAll('[data-ms-observation]');
      for(var i=0;i<choices.length;i++)(function(button){
        button.addEventListener('click',function(){
          m.setObservation(button.getAttribute('data-ms-observation'),button.getAttribute('data-value'));
          render();
        },false);
      })(choices[i]);
    }
    w.addEventListener('error',function(event){
      if(event&&event.target&&event.target.tagName==='SCRIPT'){
        m.ingestLine('[-] Script load error: '+(event.target.src||'unknown'));
        queueRender();
      }
    },true);
    w.setInterval(render,1000);render();
  }
  if(d.readyState==='loading')d.addEventListener('DOMContentLoaded',init);
  else init();
})(window,document);
