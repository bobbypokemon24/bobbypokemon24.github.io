/* MotoSquid static asset audit regression tests. Node builtins, zero external services. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname,'..','dashboard.js'),'utf8');
const model = require('../dashboard-model.js');
const html = fs.readFileSync(path.join(__dirname,'..','hen.html'),'utf8');

class Element {
  constructor(){this.children=[];this.content='';this.attrs={};this.handlers={};this.style={};this.value='';this.tagName='DIV';this.open=false;}
  appendChild(x){this.children.push(x);return x;}
  removeChild(x){this.children.splice(this.children.indexOf(x),1);return x;}
  get firstChild(){return this.children[0]||null;}
  get textContent(){return this.content+this.children.map(x=>x.textContent||'').join('');}
  set textContent(v){this.content=String(v);this.children=[];}
  setAttribute(key,value){this.attrs[key]=String(value);}
  getAttribute(key){return this.attrs[key];}
  addEventListener(type,fn){this.handlers[type]=fn;}
  click(){if(this.handlers.click)this.handlers.click();}
  focus(){} select(){} remove(){}
}
function browser(fetchImplementation,timeoutFirst){
  const ids=Array.from(html.matchAll(/ id="([^"]+)"/g),x=>x[1]);
  const nodes=Object.fromEntries(ids.map(id=>[id,new Element()]));
  nodes.console.textContent='[POC] round=143|idx=1|ret=0x0\n[+] pid = 96\n';
  const document={
    readyState:'complete',body:new Element(),
    getElementById(id){return nodes[id]||null;},
    createElement(tag){const x=new Element();x.tagName=tag.toUpperCase();return x;},
    createTextNode(v){const x=new Element();x.textContent=v;return x;},
    querySelectorAll(){return [];}
  };
  let triggered=false;
  const requests=[];
  const window={
    MotoSquidDiagnostics:model,POC_SCRIPT:'payload.probe757.js',POC_ROUNDS:144,
    navigator:{},Blob,sessionStorage:{getItem(){return '0';},setItem(){}},
    URL:{createObjectURL(){return 'blob:local';},revokeObjectURL(){}},
    setInterval(){return 1;},clearTimeout(){},addEventListener(){},
    setTimeout(fn,delay){
      if(timeoutFirst && delay===8000 && !triggered){triggered=true;Promise.resolve().then(fn);}
      return 1;
    },
    MutationObserver:class {observe(){}},
    fetch(url,options){requests.push({url,method:options.method});return fetchImplementation(url,options);}
  };
  vm.runInNewContext(source,{window,document,Date,Math,String,Number,Promise,isFinite,Object});
  return {nodes,window,requests,model:window.MotoSquidDashboard.model};
}
async function untilComplete(env){
  for(let i=0;i<1500;i++){
    if(/^Checked \d+ static paths/.test(env.nodes['ms-action-message'].textContent))return;
    await Promise.resolve();
  }
  throw new Error('Asset audit failed to finish after 1500 microtask cycles');
}
async function main(){
  // A HEAD-rejecting endpoint may still have the file, so do not call it
  // missing. Never use GET to download the ELF simply to test availability.
  const good=browser((url,options)=>{
    if(url.includes('probe757_payload.elf'))return Promise.resolve({ok:false,status:405});
    if(url.includes('dashboard.css') && options.method==='HEAD')return Promise.resolve({ok:false,status:405});
    return Promise.resolve({ok:true,status:200});
  },false);
  good.nodes['ms-audit'].click();
  await untilComplete(good);
  const paths=good.model.get().resources;
  assert.ok(paths.some(x=>x.path==='aniketoshen-release-manifest.json' && x.ok===true));
  const elf=paths.find(x=>x.path==='src/poc/probe757_payload.elf');
  assert.equal(elf.ok,null,'ELF HEAD 405 must yield unknown');
  assert.equal(good.requests.filter(x=>x.url.includes('probe757_payload.elf')&&x.method==='GET').length,0);
  assert.equal(good.requests.filter(x=>x.url.includes('dashboard.css')&&x.method==='GET').length,1);
  assert.ok(good.nodes['ms-resource-count'].textContent.includes('1 unknown'));
  console.log('PASS asset audit probes selected HEN mode, manifest and nonbinary GET fallback');

  // A hung fetch must not block the rest of the audit.
  const timed=browser((url)=>{
    if(url.startsWith('src/main.js'))return new Promise(()=>{});
    return Promise.resolve({ok:true,status:200});
  },true);
  timed.nodes['ms-audit'].click();
  await untilComplete(timed);
  const resources=timed.model.get().resources;
  assert.equal(resources.find(x=>x.path==='src/main.js').ok,null);
  assert.ok(timed.nodes['ms-action-message'].textContent.includes('1 timed out'));
  assert.ok(resources.some(x=>x.path==='dashboard-model.js'&&x.ok===true));
  assert.ok(!timed.model.get().warnings.some(x=>x.includes('src/main.js')));
  console.log('PASS hung request yields UNKNOWN and audit continues without false 404');

  // A definite HTTP 404 is a failure, whereas an unavailable HEAD check isn't.
  const bad=browser((url)=>Promise.resolve(url.includes('dashboard.css')?{ok:false,status:404}:{ok:true,status:200}),false);
  bad.nodes['ms-audit'].click();
  await untilComplete(bad);
  assert.equal(bad.model.get().resources.find(x=>x.path==='dashboard.css').ok,false);
  assert.ok(bad.model.get().warnings.some(x=>x.includes('dashboard.css')));
  console.log('PASS HTTP 404 is accurately classified as an unavailable static asset');

  // Imported evidence cannot elevate browser status into physical HEN success.
  const imported=browser(()=>Promise.resolve({ok:true,status:200}),false);
  imported.nodes['ms-hen-log'].value='boot step: util\nboot step: daemon\nboot step: toolbox wait\nboot step: done\nToolbox online for SceShellUI pid=60';
  imported.nodes['ms-import-log'].click();
  assert.equal(imported.model.get().code,'partial');
  assert.ok(imported.window.MotoSquidDashboard.report().includes('EXTERNAL HEN EVIDENCE'));
  assert.ok(imported.window.MotoSquidDashboard.report().toLowerCase().includes('not independently verified'));
  console.log('PASS imported logs retain provenance and never claim HEN confirmed');

  console.log('ALL 4 ASSET AUDIT TESTS PASSED');
}
main().catch(e=>{console.error(e);process.exitCode=1;});
