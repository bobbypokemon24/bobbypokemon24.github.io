/* PS5 Work Bridge v0.1. Read-only saved snapshots; NO PS5 commands/proxy. */
const enc = new TextEncoder();
const headers = {
  "cache-control":"no-store, private, max-age=0",
  "x-content-type-options":"nosniff",
  "x-frame-options":"DENY",
  "referrer-policy":"no-referrer",
  "content-security-policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
};
function res(body,status=200,extra={}) {return new Response(body,{status,headers:{...headers,...extra}});}
function json(body,status=200,extra={}) {return res(JSON.stringify(body),status,{"content-type":"application/json; charset=utf-8",...extra});}
function html(body,status=200,extra={}) {return res(body,status,{"content-type":"text/html; charset=utf-8",...extra});}
function escapeHtml(x) {return String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function eq(a,b) {
  const x=enc.encode(String(a)),y=enc.encode(String(b));
  let d=x.length^y.length;
  for(let i=0;i<Math.max(x.length,y.length);i++) d|=(x[i]||0)^(y[i]||0);
  return d===0;
}
function configured(e) {return !!(e&&e.SNAPSHOTS&&["INGEST_TOKEN","READ_PASSWORD","SESSION_KEY"].every(k=>typeof e[k]==="string"&&e[k].length>=24));}
async function hmac(message,secret) {
  const k=await crypto.subtle.importKey("raw",enc.encode(secret),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
  const signed=await crypto.subtle.sign("HMAC",k,enc.encode(message));
  return Array.from(new Uint8Array(signed),x=>x.toString(16).padStart(2,"0")).join("");
}
function cookie(r,key) {
  const part=(r.headers.get("cookie")||"").split(";").map(x=>x.trim()).find(x=>x.startsWith(key+"="));
  return part?part.slice(key.length+1):"";
}
async function authorized(r,e) {
  const pieces=cookie(r,"ps5_bridge_session").split(".");
  if(pieces.length!==3||pieces[0]!=="v1"||!/^\d{10,13}$/.test(pieces[1])||!/^[0-9a-f]{64}$/.test(pieces[2]))return false;
  const expiration=Number(pieces[1]);
  if(!Number.isSafeInteger(expiration)||expiration<Math.floor(Date.now()/1000))return false;
  return eq(pieces[2],await hmac("v1."+pieces[1],e.SESSION_KEY));
}
function sameOrigin(r) {const o=r.headers.get("origin");return !o||o===new URL(r.url).origin;}
const num=(x,min,max)=>typeof x==="number"&&Number.isFinite(x)&&x>=min&&x<=max?Math.round(x*100)/100:null;
const version=x=>typeof x==="string"&&/^[a-zA-Z0-9. -]{1,32}$/.test(x)?x:"unknown";
function clean(data) {
  if(!data||typeof data!=="object"||Array.isArray(data)||data.schema!==1)throw Error("schema");
  const l=data.live,s=data.services;
  if(!l||!s||typeof l!=="object"||typeof s!=="object"||Array.isArray(l)||Array.isArray(s))throw Error("structure");
  const out={schema:1,firmware:version(data.firmware),hen_version:version(data.hen_version),
    services:{daemon:s.daemon===true,toolbox:s.toolbox===true,kstuff:s.kstuff===true},
    live:{
      cpu_temperature_c:num(l.cpu_temperature_c,-20,125),
      soc_temperature_c:num(l.soc_temperature_c,-20,125),
      fan_percent:num(l.fan_percent,0,100),
      memory_total_mb:num(l.memory_total_mb,0,100000),
      memory_used_mb:num(l.memory_used_mb,0,100000),
      storage_free_bytes:num(l.storage_free_bytes,0,1e15),
      shell_fps:num(l.shell_fps,0,500),
      uptime_seconds:num(l.uptime_seconds,0,1e10)
    }};
  if(Object.values(out.live).every(x=>x===null))throw Error("no measurements");
  return out;
}
function layout(content) {
  return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
    +'<title>PS5 Work Bridge</title><style>body{margin:0;background:#111821;color:#eef4fb;font:16px/1.5 system-ui,-apple-system,sans-serif}'
    +'main{max-width:680px;margin:6vh auto;padding:20px}h1{font-size:26px}article{padding:22px;background:#1d2834;border:1px solid #384857;border-radius:15px}'
    +'input,button{font:inherit;padding:10px;border-radius:8px}input{background:#111821;color:white;border:1px solid #91a9ba;width:90%}'
    +'button{border:0;background:#a4d9ee;color:#13232c}a{color:#a4d9ee}small{color:#b0bfca}'
    +'dl{display:grid;grid-template-columns:1fr auto;gap:10px}dd{margin:0;text-align:right;font-weight:bold}.warn{color:#ffd18a}</style>'
    +'<main><h1>PS5 Work Bridge</h1>'+content
    +'<p><small>Read-only saved snapshots. No live PS5 connection, commands, file access, or payload execution.</small></p></main></html>';
}
function loginPage(message="") {
  return layout('<article><h2>Private dashboard</h2><p>Log in to view the last manually uploaded status snapshot.</p>'
  +(message?'<p class="warn">'+escapeHtml(message)+'</p>':'')
  +'<form method="post" action="/login"><label for="pwd">Dashboard password</label><p><input id="pwd" type="password" name="password" required autocomplete="current-password"></p><button>Sign in</button></form></article>');
}
async function read(e) {
  const text=await e.SNAPSHOTS.get("latest");
  if(!text)return null;
  try {
    const x=JSON.parse(text), age=Math.floor((Date.now()-Date.parse(x.received_at))/1000);
    if(!x.snapshot||!Number.isFinite(age))return null;
    return {...x,age_seconds:age,fresh:age>=0&&age<=600};
  }catch{return null;}
}
function dashboard(x) {
  let part;
  if(!x) part='<article><h2>No snapshot yet</h2><p>Run the iPhone Safari Share Sheet Shortcut to upload the next status snapshot.</p></article>';
  else {
    const s=x.snapshot,l=s.live;
    const display=(n,suffix="")=>n===null?"Not reported":escapeHtml(n)+suffix;
    const entries=[
      ["Firmware",s.firmware],["HEN",s.hen_version],
      ["Daemon / Toolbox / kstuff",[s.services.daemon,s.services.toolbox,s.services.kstuff].map(v=>v?"on":"off").join(" / ")],
      ["CPU",display(l.cpu_temperature_c," °C")],["SoC",display(l.soc_temperature_c," °C")],
      ["Fan",display(l.fan_percent," %")],["Shell FPS",display(l.shell_fps)],
      ["Memory used",display(l.memory_used_mb," MB")],
      ["Memory total",display(l.memory_total_mb," MB")],
      ["Storage free",l.storage_free_bytes===null?"Not reported":Math.round(l.storage_free_bytes/1e9)+" GB"],
      ["Uptime",display(l.uptime_seconds," seconds")]
    ];
    part='<article><h2 class="'+(x.fresh?'':'warn')+'">'+(x.fresh?'Recent snapshot':'STALE snapshot')+'</h2>'
      +'<p>Received '+escapeHtml(x.received_at)+'; '+Math.max(0,x.age_seconds)+' seconds old.</p>'
      +'<p>Saved data, NOT proof the PS5 is online now.</p><dl>'
      +entries.map(([k,v])=>'<dt>'+escapeHtml(k)+'</dt><dd>'+v+'</dd>').join('')
      +'</dl></article><p><a href="/api/snapshot">Protected JSON</a></p>';
  }
  return layout(part+'<form method="post" action="/logout"><button>Sign out</button></form>');
}
export default {
  async fetch(request,env) {
    const path=new URL(request.url).pathname;
    if(new URL(request.url).protocol!=="https:")return json({error:"HTTPS_REQUIRED"},400);
    if(path==="/health"&&request.method==="GET")return json({service:"ps5-work-bridge",mode:"snapshot-only",api:1});
    if(!configured(env))return json({error:"NOT_CONFIGURED"},503);
    try{
      if(path==="/api/ingest") {
        if(request.method!=="POST")return json({error:"METHOD_NOT_ALLOWED"},405);
        if(!eq(request.headers.get("authorization")||"","Bearer "+env.INGEST_TOKEN))return json({error:"UNAUTHORIZED"},401);
        if(!(request.headers.get("content-type")||"").toLowerCase().startsWith("application/json"))return json({error:"JSON_REQUIRED"},415);
        const body=await request.text();
        if(enc.encode(body).length>8192)return json({error:"TOO_LARGE"},413);
        let parsed;try{parsed=JSON.parse(body)}catch{return json({error:"INVALID_JSON"},400)}
        let snapshot;try{snapshot=clean(parsed)}catch{return json({error:"INVALID_SNAPSHOT"},400)}
        const received_at=new Date().toISOString();
        await env.SNAPSHOTS.put("latest",JSON.stringify({snapshot,received_at}),{expirationTtl:86400});
        return json({ok:true,received_at,mode:"saved-snapshot-only"});
      }
      if(path==="/login"&&request.method==="POST") {
        if(!sameOrigin(request))return json({error:"BAD_ORIGIN"},403);
        const form=await request.formData(),pwd=form.get("password");
        if(typeof pwd!=="string"||pwd.length>512||!eq(pwd,env.READ_PASSWORD))return html(loginPage("Wrong password"),401);
        const exp=Math.floor(Date.now()/1000)+1200,sig=await hmac("v1."+exp,env.SESSION_KEY);
        return res("",303,{location:"/","set-cookie":"ps5_bridge_session=v1."+exp+"."+sig+"; Path=/; Max-Age=1200; HttpOnly; Secure; SameSite=Strict"});
      }
      if(path==="/logout"&&request.method==="POST") {
        if(!sameOrigin(request))return json({error:"BAD_ORIGIN"},403);
        return res("",303,{location:"/","set-cookie":"ps5_bridge_session=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict"});
      }
      if(path==="/"&&request.method==="GET") {
        if(!await authorized(request,env))return html(loginPage());
        return html(dashboard(await read(env)));
      }
      if(path==="/api/snapshot"&&request.method==="GET") {
        if(!await authorized(request,env))return json({error:"UNAUTHORIZED"},401);
        return json({data:await read(env),mode:"saved-snapshot-only"});
      }
      return json({error:"NOT_FOUND_OR_NOT_ALLOWED"},404);
    }catch{return json({error:"INTERNAL_ERROR"},500);}
  }
};