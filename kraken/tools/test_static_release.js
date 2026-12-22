#!/usr/bin/env node
// Read-only Kraken GitHub Pages release checks.
// No exploit code is loaded or executed, no device/network access occurs.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const cp = require('node:child_process');

const root = path.resolve(__dirname, '..');
function load(name) {return fs.readFileSync(path.join(root,name),'utf8');}
function file(name) {
  const f = path.join(root,name);
  assert.ok(fs.existsSync(f) && fs.statSync(f).size > 0, 'missing/empty '+name);
  return f;
}
const index = load('index.html');
const main = load('src/main.js');
const info = load('BUILD_INFO.txt');
let checks = 0;
function check(label,fn) {fn();checks++;console.log('PASS '+label);}

check('manual-only entry, no automatic jailbreak or HEN',()=>{
  assert.match(index, /window\.AUTO_JAILBREAK\s*=\s*false\s*;/);
  assert.match(index, /window\.HEN_AUTO_LOAD\s*=\s*false\s*;/);
  assert.match(index, /window\.HEN_AUTOLOAD_URL\s*=\s*'https:\/\/bobbypokemon24\.github\.io\/kraken\/bootstrapper\.elf'/);
  assert.match(main, /HEN never autoloads/);
});
check('PS5 14.00 exploit and assets present',()=>{
  assert.match(index,/window\.POC_SCRIPT\s*=\s*'payload\.probe757\.js'/);
  assert.match(index,/script\.src\s*=\s*'src\/main\.js\?v='/);
  for(const asset of [
    'src/main.js','src/core.js','src/userland.js','src/firmware/impl.js',
    'src/firmware/offsets/14.00.js','src/firmware/calibration/14.00.js',
    'src/poc/payload.probe757.js','src/poc/probe757_payload.elf',
    'src/native/boot.js','src/native/rop.js','src/native/call.js',
    'src/native/arena.js','src/webkit/arw.js','assets/kraken-banner.jpg'
  ]) file(asset);
});
check('static HEN handoff retains uncertain-result safeguards',()=>{
  for(const name of ['inkjetHenUnverified','inkjetObserveHenVisible','inkjetObserveHenMissing','inkjetHenHandoffDetail'])
    assert.ok(main.includes('function '+name+'('), 'missing '+name);
  assert.match(main, /127\.0\.0\.1:9021/);
  assert.match(main, /browser\/network error/);
  assert.match(index,/No jailbreak or HEN run starts automatically/);
});
check('host-only HEN status not mistaken for GitHub Pages status',()=>{
  assert.match(main,/Standalone GitHub Pages mode/);
  assert.match(main, /if \(globalThis\.HEN_AUTOLOAD_URL\)/);
  assert.match(index,/Known data-loss issue/);
});
check('published bootstrapper matches pinned original (not untested newer upstream)',()=>{
  const f = file('bootstrapper.elf');
  const n = fs.statSync(f).size;
  assert.equal(n,46504920,'original bootstrapper size unexpectedly changed');
  const sha=crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
  assert.equal(sha,'8feb5d5c452bc899cafd3492c63d13e39edad36ef1bfdaf8c9f0e951d46e71fd');
  assert.match(info,/Pinned upstream commit: f75b43bb430d22b2d63ce3d6b11259d718ae5e30/);
});
check('JavaScript source parses',()=>{
  for(const asset of ['src/main.js','src/core.js','src/userland.js','src/poc/payload.probe757.js'])
    cp.execFileSync(process.execPath,['--check',file(asset)],{stdio:'pipe',timeout:15000});
});
console.log('ALL '+checks+' KRAKEN STATIC RELEASE CHECKS PASSED');
