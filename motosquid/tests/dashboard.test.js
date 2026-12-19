/* MotoSquid dashboard regression tests. Node.js built-ins only; no PS5 exploit execution. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const directory = path.resolve(__dirname, '..');
const Model = require('../dashboard-model.js').Model;
let passed = 0;
function check(title, fn) { fn(); passed++; process.stdout.write('PASS ' + title + '\n'); }
const positive = [
  '[POC] round=89|idx=1|tag=errno|ret=0x0',
  '[P722-DIAG] local report: final=yes last=P722$',
  '[P722-DIAG] setup: leak=some ready=1 hit=120 phase=cleanup',
  '[P722-DIAG] kernel: rootOk=1 rootFinal=1 gpuDirect=1 verifyOk=1',
  '[P722-DIAG] write checks: G2 match=1 K verifyOk=1 K readMatch=1',
  '[+] pid = 80'
];
function scenario(lines, menu, now) {
  const model = new Model({startedAt:1000,attempt:3});
  (lines || []).forEach(x => model.ingestLine(x,2000));
  if (menu) model.setMenu(menu);
  return model.get(now || 3000);
}
function status(lines, menu, wanted) { assert.equal(scenario(lines,menu).code,wanted); }
check('idle is not success',()=>status([],null,'idle'));
check('PID is partial, not kernel success',()=>status(['[+] pid = 94'],null,'partial'));
check('90-round PID is partial',()=>status(['[POC] round=89|idx=1|tag=errno|ret=0x1','[+] pid = 80'],null,'partial'));
check('reported JS errors fail',()=>status(['[-] Failed to load script: src/main.js'],null,'failed'));
check('verified markers without device confirmation are partial',()=>status(positive,null,'partial'));
check('verified markers and visible menu are confirmed',()=>status(positive,'yes','confirmed'));
check('visible menu without kernel evidence cannot confirm',()=>status(['[+] pid = 80'],'yes','partial'));
check('contradictory final proof / absent menu is inconclusive',()=>status(positive,'no','inconclusive'));
// Contradictory success and failure proof must never be silently treated as confirmed.
check('positive proof with failed prerequisite is inconclusive',()=>status(positive.concat(['[P722-DIAG] setup: leak=none ready=0 hit=-1 phase=cleanup']),null,'inconclusive'));
check('positive proof with failed condition is inconclusive',()=>status(positive.concat(['[P722-DIAG] conditions: P722L fail=cond ready=0 err=0']),null,'inconclusive'));
check('positive proof with failed final write is inconclusive',()=>status(positive.concat(['[P722-DIAG] kernel: rootOk=1 rootFinal=0 gpuDirect=0 verifyOk=0']),null,'inconclusive'));
// When successful write proof is absent, an explicit failed prerequisite is a failure.
const incomplete = ['[POC] round=89|idx=1|tag=errno|ret=0x0', '[P722-DIAG] local report: final=yes last=P722$', '[+] pid = 80'];
check('reclaim prerequisite failure without proof is failed',()=>status(incomplete.concat(['[P722-DIAG] setup: leak=none ready=0 hit=-1 phase=cleanup']),null,'failed'));
check('payload condition failure without proof is failed',()=>status(incomplete.concat(['[P722-DIAG] conditions: P722L fail=cond ready=0 err=0']),null,'failed'));
check('kernel-write failure without proof is failed',()=>status(incomplete.concat(['[P722-DIAG] kernel: rootOk=1 rootFinal=0 gpuDirect=0 verifyOk=0']),null,'failed'));
check('missing final payload marker not confirmed',()=>status(['[POC] round=89|idx=1|tag=errno|ret=0x0','[+] pid = 80'],'yes','partial'));
check('stalled midway is inconclusive',()=>{
  const m = new Model({startedAt:1000}); m.ingestLine('[POC] round=3|idx=1|tag=errno|ret=0x0',2000);
  assert.equal(m.get(40000).code,'inconclusive');
});
check('invalid round not counted',()=>assert.equal(scenario(['[POC] round=9000|idx=1|ret=0x0']).roundsDone,0));
check('out-of-order rounds never reduce progress',()=>assert.equal(scenario(['[POC] round=13|idx=1|ret=0x0','[POC] round=4|idx=1|ret=0x0']).roundsDone,14));
check('technical logs bounded',()=>{
  const m=new Model({startedAt:1000});for(let i=0;i<1700;i++)m.ingestLine('[POC] round=1|idx=1|ret=0x0',2000);
  assert.equal(m.get(3000).records.length,1600);
});
check('resource errors become warnings',()=>{
  const m=new Model({startedAt:1000});m.reportResource('src/example.js',false,'HTTP 404');
  assert.ok(m.get(3000).warnings.some(x=>x.includes('example.js')));
});
check('diagnostic section parsing',()=>{
  const r=scenario(positive);
  assert.equal(r.diagnostics['kernel'].verifyOk,'1');
  assert.equal(r.finalSeen,true);
});
check('index preserves payload config',()=>{
  const html=fs.readFileSync(path.join(directory,'index.html'),'utf8');
  assert.match(html,/window\.POC_SCRIPT\s*=\s*'payload\.probe722\.js';/);
  assert.equal((html.match(/<pre id="console"/g)||[]).length,1);
});
check('new scripts and CSS referenced and present',()=>{
  const html=fs.readFileSync(path.join(directory,'index.html'),'utf8');
  for(const name of ['dashboard-model.js','dashboard.js','dashboard.css']) {
    assert.ok(fs.existsSync(path.join(directory,name)));
    assert.ok(html.includes(name+'?v='));
  }
});
check('dashboard JavaScript compiles without browser',()=>{
  const js=fs.readFileSync(path.join(directory,'dashboard.js'),'utf8');
  new vm.Script(js,{filename:'dashboard.js'});
});
check('dashboard DOM node IDs are unique',()=>{
  const html=fs.readFileSync(path.join(directory,'index.html'),'utf8');
  const ids=Array.from(html.matchAll(/ id="([^"]+)"/g),x=>x[1]);
  assert.equal(new Set(ids).size,ids.length);
});
function Element() {this.children=[];this._content='';this.style={};this.attrs={};this.handlers={};this.value='';this.open=false;this.tagName='DIV';}
Element.prototype.appendChild=function(x){this.children.push(x);return x;};
Element.prototype.removeChild=function(x){this.children.splice(this.children.indexOf(x),1);return x;};
Object.defineProperty(Element.prototype,'firstChild',{get:function(){return this.children[0]||null;}});
Object.defineProperty(Element.prototype,'textContent',{
  get:function(){return this._content+this.children.map(x=>x.textContent||'').join('');},
  set:function(s){this._content=String(s);this.children=[];}
});
Element.prototype.setAttribute=function(k,v){this.attrs[k]=String(v);};
Element.prototype.addEventListener=function(name,handler){this.handlers[name]=handler;};
Element.prototype.focus=function(){};Element.prototype.select=function(){};
Element.prototype.click=function(){if(this.handlers.click)this.handlers.click();};
Element.prototype.remove=function(){};
function makeBrowser() {
  const html=fs.readFileSync(path.join(directory,'index.html'),'utf8');
  const ids=Array.from(html.matchAll(/ id="([^"]+)"/g),x=>x[1]);
  const nodes=Object.fromEntries(ids.map(id=>[id,new Element()]));
  nodes.console.textContent='[POC] round=89|idx=1|tag=errno|ret=0x0\n[+] pid = 80\n';
  const doc={
    readyState:'complete',
    getElementById:function(id){return nodes[id]||null;},
    createElement:function(tag){let x=new Element();x.tagName=tag.toUpperCase();return x;},
    createTextNode:function(s){let x=new Element();x.textContent=s;return x;},
    body:new Element()
  };
  const win={
    MotoSquidDiagnostics:require('../dashboard-model.js'),
    sessionStorage:{getItem:function(){return '0';},setItem:function(){}},
    navigator:{},Blob:Blob,
    URL:{createObjectURL:function(){return 'blob:local';},revokeObjectURL:function(){}},
    addEventListener:function(){},setInterval:function(){},setTimeout:function(){return 1;},
    MutationObserver:function(){this.observe=function(){};},
    fetch:function(){return Promise.resolve({ok:true,status:200});}
  };
  return {nodes,doc,win};
}
check('UI smoke loads and renders partial outcome',()=>{
  const env=makeBrowser();
  const js=fs.readFileSync(path.join(directory,'dashboard.js'),'utf8');
  vm.runInNewContext(js,{window:env.win,document:env.doc,Date:Date,Math:Math,String:String,Number:Number});
  assert.match(env.nodes['ms-status'].textContent,/Partial Completion/);
  assert.equal(env.nodes['ms-pid'].textContent,'80');
  assert.equal(env.nodes['ms-rounds'].textContent,'90 / 90');
  assert.ok(env.win.MotoSquidDashboard.report().includes('RAW TECHNICAL LOG'));
  env.nodes['ms-menu-yes'].click();
  assert.equal(env.win.MotoSquidDashboard.model.menu,'yes');
  assert.match(env.nodes['ms-status'].textContent,/Partial Completion/);
  env.nodes['ms-copy'].click();
  assert.ok(env.nodes['ms-report-text'].value.includes('PID: 80'));
  env.nodes['ms-export'].click();
});
console.log('ALL '+passed+' TESTS PASSED');
,'[+] pid = 80'];
check('reclaim prerequisite failure is failed',()=>status(incomplete.concat(['[P722-DIAG] setup: leak=none ready=0 hit=-1 phase=cleanup']),null,'failed'));
check('payload condition failure is failed',()=>status(incomplete.concat(['[P722-DIAG] conditions: P722L fail=cond ready=0 err=0']),null,'failed'));
check('kernel-write verification failure is failed',()=>status(incomplete.concat(['[P722-DIAG] kernel: rootOk=1 rootFinal=0 gpuDirect=0 verifyOk=0']),null,'failed'));
check('missing final payload marker not confirmed',()=>status(['[POC] round=89|idx=1|tag=errno|ret=0x0','[+] pid = 80'],'yes','partial'));
check('stalled midway is inconclusive',()=>{
  const m = new Model({startedAt:1000}); m.ingestLine('[POC] round=3|idx=1|tag=errno|ret=0x0',2000);
  assert.equal(m.get(40000).code,'inconclusive');
});
check('invalid round not counted',()=>assert.equal(scenario(['[POC] round=9000|idx=1|ret=0x0']).roundsDone,0));
check('out-of-order rounds never reduce progress',()=>assert.equal(scenario(['[POC] round=13|idx=1|ret=0x0','[POC] round=4|idx=1|ret=0x0']).roundsDone,14));
check('technical logs bounded',()=>{
  const m=new Model({startedAt:1000});for(let i=0;i<1700;i++)m.ingestLine('[POC] round=1|idx=1|ret=0x0',2000);
  assert.equal(m.get(3000).records.length,1600);
});
check('resource errors become warnings',()=>{
  const m=new Model({startedAt:1000});m.reportResource('src/example.js',false,'HTTP 404');
  assert.ok(m.get(3000).warnings.some(x=>x.includes('example.js')));
});
check('diagnostic section parsing',()=>{
  const r=scenario(positive);
  assert.equal(r.diagnostics['kernel'].verifyOk,'1');
  assert.equal(r.finalSeen,true);
});
check('index preserves payload config',()=>{
  const html=fs.readFileSync(path.join(directory,'index.html'),'utf8');
  assert.match(html,/window\.POC_SCRIPT\s*=\s*'payload\.probe722\.js';/);
  assert.equal((html.match(/<pre id="console"/g)||[]).length,1);
});
check('new scripts and CSS referenced and present',()=>{
  const html=fs.readFileSync(path.join(directory,'index.html'),'utf8');
  for(const name of ['dashboard-model.js','dashboard.js','dashboard.css']) {
    assert.ok(fs.existsSync(path.join(directory,name)));
    assert.ok(html.includes(name+'?v='));
  }
});
check('dashboard JavaScript compiles without browser',()=>{
  const js=fs.readFileSync(path.join(directory,'dashboard.js'),'utf8');
  new vm.Script(js,{filename:'dashboard.js'});
});
check('dashboard DOM node IDs are unique',()=>{
  const html=fs.readFileSync(path.join(directory,'index.html'),'utf8');
  const ids=Array.from(html.matchAll(/ id="([^"]+)"/g),x=>x[1]);
  assert.equal(new Set(ids).size,ids.length);
});
function Element() {this.children=[];this._content='';this.style={};this.attrs={};this.handlers={};this.value='';this.open=false;this.tagName='DIV';}
Element.prototype.appendChild=function(x){this.children.push(x);return x;};
Element.prototype.removeChild=function(x){this.children.splice(this.children.indexOf(x),1);return x;};
Object.defineProperty(Element.prototype,'firstChild',{get:function(){return this.children[0]||null;}});
Object.defineProperty(Element.prototype,'textContent',{
  get:function(){return this._content+this.children.map(x=>x.textContent||'').join('');},
  set:function(s){this._content=String(s);this.children=[];}
});
Element.prototype.setAttribute=function(k,v){this.attrs[k]=String(v);};
Element.prototype.addEventListener=function(name,handler){this.handlers[name]=handler;};
Element.prototype.focus=function(){};Element.prototype.select=function(){};
Element.prototype.click=function(){if(this.handlers.click)this.handlers.click();};
Element.prototype.remove=function(){};
function makeBrowser() {
  const html=fs.readFileSync(path.join(directory,'index.html'),'utf8');
  const ids=Array.from(html.matchAll(/ id="([^"]+)"/g),x=>x[1]);
  const nodes=Object.fromEntries(ids.map(id=>[id,new Element()]));
  nodes.console.textContent='[POC] round=89|idx=1|tag=errno|ret=0x0\n[+] pid = 80\n';
  const doc={
    readyState:'complete',
    getElementById:function(id){return nodes[id]||null;},
    createElement:function(tag){let x=new Element();x.tagName=tag.toUpperCase();return x;},
    createTextNode:function(s){let x=new Element();x.textContent=s;return x;},
    body:new Element()
  };
  const win={
    MotoSquidDiagnostics:require('../dashboard-model.js'),
    sessionStorage:{getItem:function(){return '0';},setItem:function(){}},
    navigator:{},Blob:Blob,
    URL:{createObjectURL:function(){return 'blob:local';},revokeObjectURL:function(){}},
    addEventListener:function(){},setInterval:function(){},setTimeout:function(){return 1;},
    MutationObserver:function(){this.observe=function(){};},
    fetch:function(){return Promise.resolve({ok:true,status:200});}
  };
  return {nodes,doc,win};
}
check('UI smoke loads and renders partial outcome',()=>{
  const env=makeBrowser();
  const js=fs.readFileSync(path.join(directory,'dashboard.js'),'utf8');
  vm.runInNewContext(js,{window:env.win,document:env.doc,Date:Date,Math:Math,String:String,Number:Number});
  assert.match(env.nodes['ms-status'].textContent,/Partial Completion/);
  assert.equal(env.nodes['ms-pid'].textContent,'80');
  assert.equal(env.nodes['ms-rounds'].textContent,'90 / 90');
  assert.ok(env.win.MotoSquidDashboard.report().includes('RAW TECHNICAL LOG'));
  env.nodes['ms-menu-yes'].click();
  assert.equal(env.win.MotoSquidDashboard.model.menu,'yes');
  assert.match(env.nodes['ms-status'].textContent,/Partial Completion/);
  env.nodes['ms-copy'].click();
  assert.ok(env.nodes['ms-report-text'].value.includes('PID: 80'));
  env.nodes['ms-export'].click();
});
console.log('ALL '+passed+' TESTS PASSED');
