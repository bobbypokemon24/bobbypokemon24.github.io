import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/worker.js";

function setup() {
  const records=new Map();
  const env={
    INGEST_TOKEN:"UPLOAD_TOKEN_abcdefghijklmnopqrs1234567890",
    READ_PASSWORD:"READ_PASSWORD_abcdefghijklmnopqrs1234567890",
    SESSION_KEY:"SESSION_SECRET_abcdefghijklmnopqrs1234567890",
    SNAPSHOTS:{
      async get(key){return records.get(key)||null;},
      async put(key,value){records.set(key,value);}
    }
  };
  return {env,records};
}
const root="https://ps5-bridge.example.workers.dev";
const req=(path,init={})=>new Request(root+path,init);
const data={
  schema:1,firmware:"14.00",hen_version:"0.04w",
  services:{daemon:true,kstuff:true,toolbox:true},
  live:{
    cpu_temperature_c:35,soc_temperature_c:34,fan_percent:12.79,
    memory_total_mb:16384,memory_used_mb:5175,
    storage_free_bytes:636046278656,shell_fps:59.94,uptime_seconds:3229
  },
  ip:"192.168.1.42",serial:"SHOULD_NOT_LEAK",user:"PRIVATE_ACCOUNT"
};
function upload(env,body=data,auth=env.INGEST_TOKEN) {
  return worker.fetch(req("/api/ingest",{
    method:"POST",
    headers:{"authorization":"Bearer "+auth,"content-type":"application/json"},
    body:JSON.stringify(body)
  }),env);
}
async function login(env,password=env.READ_PASSWORD) {
  return worker.fetch(req("/login",{method:"POST",body:new URLSearchParams({password})}),env);
}
test("health endpoint does not expose console access",async()=>{
  const {env}=setup();
  const r=await worker.fetch(req("/health"),env);
  assert.equal(r.status,200);
  assert.equal((await r.json()).mode,"snapshot-only");
});
test("unconfigured service fails closed",async()=>{
  const r=await worker.fetch(req("/"),{});
  assert.equal(r.status,503);
});
test("upload requires secret; incorrect credentials cannot write KV",async()=>{
  const {env,records}=setup();
  assert.equal((await upload(env,data,"incorrect-secret")).status,401);
  assert.equal((await worker.fetch(req("/api/ingest",{method:"POST",body:JSON.stringify(data)}),env)).status,401);
  assert.equal(records.size,0);
});
test("worker only stores allowlisted telemetry, never identifiers",async()=>{
  const {env,records}=setup();
  const r=await upload(env);
  assert.equal(r.status,200);
  const record=records.get("latest");
  assert.ok(record);
  assert.doesNotMatch(record,/192\.168\.1\.42|SHOULD_NOT_LEAK|PRIVATE_ACCOUNT/);
  assert.match(record,/"cpu_temperature_c":35/);
  assert.match(record,/"hen_version":"0.04w"/);
});
test("malformed upload and dangerous commands are refused",async()=>{
  const {env}=setup();
  assert.equal((await upload(env,{...data,schema:2})).status,400);
  const bad=await worker.fetch(req("/api/ingest",{method:"POST",headers:{
    authorization:"Bearer "+env.INGEST_TOKEN,"content-type":"application/json"
  },body:"not JSON"}),env);
  assert.equal(bad.status,400);
  const power=await worker.fetch(req("/api/v1/system/power",{method:"POST"}),env);
  assert.equal(power.status,404);
});
test("dashboard and snapshot API require a valid signed session",async()=>{
  const {env}=setup();
  assert.equal((await worker.fetch(req("/api/snapshot"),env)).status,401);
  assert.equal((await login(env,"not-my-password")).status,401);
  const lr=await login(env);
  assert.equal(lr.status,303);
  const cookie=lr.headers.get("set-cookie");
  assert.match(cookie,/HttpOnly/);
  assert.match(cookie,/Secure/);
  assert.match(cookie,/SameSite=Strict/);
  const session=cookie.split(";")[0];
  const view=await worker.fetch(req("/",{headers:{cookie:session}}),env);
  assert.equal(view.status,200);
  assert.match(await view.text(),/No snapshot yet/);
  assert.equal((await worker.fetch(req("/api/snapshot",{headers:{cookie:session}}),env)).status,200);
  const invalid=session.slice(0,-1)+(session.endsWith("a")?"b":"a");
  assert.equal((await worker.fetch(req("/api/snapshot",{headers:{cookie:invalid}}),env)).status,401);
});
test("dashboard labels saved status as a snapshot and not live",async()=>{
  const {env}=setup();
  assert.equal((await upload(env)).status,200);
  const lr=await login(env),session=lr.headers.get("set-cookie").split(";")[0];
  const r=await worker.fetch(req("/",{headers:{cookie:session}}),env);
  assert.equal(r.status,200);
  const body=await r.text();
  assert.match(body,/Recent snapshot/);
  assert.match(body,/CPU/);
  assert.match(body,/35 °C/);
  assert.match(body,/NOT proof the PS5 is online now/);
});
test("cross-site authentication POST rejected",async()=>{
  const {env}=setup();
  const r=await worker.fetch(req("/login",{method:"POST",headers:{origin:"https://evil.example"},body:new URLSearchParams({password:env.READ_PASSWORD})}),env);
  assert.equal(r.status,403);
});
