/* Offline regression tests for Inkjet GitHub Pages HEN status handling.
   No network, payload execution, DNS or console interaction. */
'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');

const js = fs.readFileSync('kraken/src/main.js','utf8');
const start = js.indexOf('//#region Inkjet launcher UI');
assert.ok(start >= 0,'Inkjet UI region must exist');
const source = js.slice(start);
let passed = 0;
function check(name,fn) { fn();passed++;process.stdout.write('PASS '+name+'\n'); }
function harness() {
  let requests = [];
  let delayedCalls = 0;
  const elements = {
    'hen-guide': {hidden:true},
    'hen-diagnostic-detail': {textContent:''},
    'hen-observation-result': {textContent:''},
    'hen-direct-link': {hidden:true,href:'',removeAttribute:function(key){delete this[key]}},
    'hen-confirm-visible': {addEventListener(){}},
    'hen-confirm-missing': {addEventListener(){}},
    'btn-existing-jb': {disabled:false,addEventListener(){}},
  };
  const xhrFactory=function() {
    this.status = 0;
    this.responseText='';
    this.open = (method,url) => {this.method=method;this.url=url};
    this.send = () => { requests.push(this); };
  };
  const ctx=vm.createContext({
    window:{},globalThis:{},
    document:{readyState:'loading',addEventListener(){},
      getElementById:id=>elements[id]||null},
    XMLHttpRequest:xhrFactory,
    send_beacon_sync(){},
    Date,
    setTimeout(){delayedCalls++;},
    setInterval(){ throw new Error('Unexpected polling on static site'); },
    console,
  });
  vm.runInContext(source,ctx,{filename:'src/main.js'});
  vm.runInContext("inkjet.jailbroken=true;inkjet.status={textContent:'',className:''};inkjet.henBtn={disabled:false,textContent:''};",ctx);
  return {
    ctx,elements,requests,
    run:(expr)=>vm.runInContext(expr,ctx),
    requestCount:()=>requests.length,
    delayedCount:()=>delayedCalls,
    status:()=>vm.runInContext('inkjet.status.textContent',ctx),
    button:()=>vm.runInContext('inkjet.henBtn',ctx),
  };
}
check('one side-effecting HEN request, no hidden auto retries after browser error',()=>{
  const h=harness();h.run("inkjetLoadHenUrl('https://example.test/bootstrapper.elf')");
  assert.equal(h.requestCount(),1);
  assert.match(h.requests[0].url,/127[.]0[.]0[.]1:9021/);
  h.requests[0].onerror();
  assert.equal(h.requestCount(),1);
  assert.equal(h.delayedCount(),0);
  assert.match(h.status(),/unverified/i);
  assert.equal(h.button().disabled,true);
  assert.equal(h.elements['hen-guide'].hidden,false);
});
check('200 OK without verified startup marker remains unverified',()=>{
  const h=harness();h.run("inkjetLoadHenUrl('https://example.test/bootstrapper.elf')");
  const xhr=h.requests[0];xhr.status=200;xhr.responseText='request accepted';xhr.onload();
  assert.match(h.status(),/unverified/i);
  assert.equal(h.button().disabled,true);
});
check('verified startup marker is not falsely represented as confirmed Toolbox',()=>{
  const h=harness();h.run("inkjetLoadHenUrl('https://example.test/bootstrapper.elf')");
  const xhr=h.requests[0];xhr.status=200;xhr.responseText='boot step: done';xhr.onload();
  assert.match(h.status(),/startup marker/i);
  assert.equal(h.button().disabled,true);
  assert.match(h.elements['hen-diagnostic-detail'].textContent,/Toolbox is still unverified/);
});
check('user-confirmed Toolbox survives stale request error and prevents duplicate sends',()=>{
  const h=harness();h.run("inkjetLoadHenUrl('https://example.test/bootstrapper.elf')");
  h.run('inkjetObserveHenVisible()');
  assert.match(h.status(),/visible on Home/i);
  assert.equal(h.button().disabled,true);
  h.requests[0].onerror();
  assert.match(h.status(),/visible on Home/i);
  h.run("inkjetLoadHenUrl('https://example.test/bootstrapper.elf')");
  assert.equal(h.requestCount(),1);
  assert.equal(h.button().disabled,true);
});
check('missing Toolbox is an observation, not a failed HEN verdict',()=>{
  const h=harness();h.run("inkjetLoadHenUrl('https://example.test/bootstrapper.elf')");
  h.requests[0].onerror();
  h.run('inkjetObserveHenMissing()');
  assert.match(h.status(),/still unknown/i);
  assert.equal(h.button().disabled,false);
  assert.match(h.elements['hen-observation-result'].textContent,/does not prove/);
});
check('manual existing-jailbreak confirmation never runs an exploit',()=>{
  const h=harness();h.run("inkjet.jailbroken=false;inkjetUseExistingJailbreak()");
  assert.equal(h.requestCount(),0);
  assert.match(h.status(),/No exploit rerun/i);
  assert.equal(h.button().disabled,false);
  assert.equal(h.elements['hen-guide'].hidden,false);
});
console.log('ALL '+passed+' HEN UI SMOKE TESTS PASSED');
