#!/usr/bin/env python3
"""Tests of Near Far Studio in a real Chrome. python3 run_tests.py [--shots DIR]
Needs: pip install playwright, a Chrome or Chromium (CHROME=/path), g++.
1 settings table = firmware table   2 decoder = the firmware's own encoder   3 damaged and split streams
4 a whole session over a fake serial port   5 the same over fake Bluetooth   6 record and replay   7 layout at 390 and 1440 px"""
import asyncio, base64, json, os, pathlib, re, subprocess, sys, tempfile
from playwright.async_api import async_playwright
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[2]; URL = (HERE.parent/"index.html").as_uri(); CORE = ROOT/"firmware/components/nf_core"
CHROME = os.environ.get("CHROME") or next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.exists(p)), None)
SHOTS = pathlib.Path(sys.argv[sys.argv.index("--shots")+1]) if "--shots" in sys.argv else None
res = []
def check(name, ok, info=""): res.append((name, bool(ok))); print(("ok    " if ok else "FAIL  ")+name+(f"   {info}" if info != "" else ""))
MOCK = """
(()=>{const cut=(u,push)=>{let i=0;while(i<u.length){const n=1+Math.random()*300|0;push(u.slice(i,i+n));i+=n}};
window.T={lines:[],pull:null};
const glasses=push=>{const g=new NF.FakeGlasses(b=>push(b));T.g=g;g.start();return g},feed=(g,s)=>{T.buf=(T.buf||'')+s;let i;while((i=T.buf.indexOf('\\n'))>=0){const l=T.buf.slice(0,i);T.buf=T.buf.slice(i+1);T.lines.push(l);g.line(l)}};
let ctl;const port={open:async o=>{T.open=o;port.readable=new ReadableStream({start(c){ctl=c}});const enc=new TextEncoder();ctl.enqueue(enc.encode('ESP-ROM:esp32s3-20210327\\r\\nrst:0x1 (POWERON)\\r\\n'));const g=glasses(b=>{if(!T.dead)cut(b,u=>ctl.enqueue(u))});port.writable=new WritableStream({write(u){feed(g,new TextDecoder().decode(u))}})},close:async()=>{T.closed=true;T.g.stop()}};
T.unplug=()=>{T.dead=true;T.g.stop();ctl.error(new Error('The device has been lost.'))};
Object.defineProperty(navigator,'serial',{configurable:true,value:{requestPort:async o=>{T.filter=o;return port}}});
const chars={};const mk=u=>{const e=new EventTarget();e.uuid=u;e.startNotifications=async()=>{e.on=true};e.writeValueWithResponse=async v=>feed(T.g,new TextDecoder().decode(v));return chars[u]=e};
Object.defineProperty(navigator,'bluetooth',{configurable:true,value:{requestDevice:async o=>{T.ble=o;const d=new EventTarget();d.gatt={disconnect(){T.g.stop();d.dispatchEvent(new Event('gattserverdisconnected'))},connect:async()=>{const n=u=>chars[u]||mk(u),by=k=>Object.values(chars).find(c=>c.uuid.startsWith(k));glasses(b=>{const image=b[2]===2||b.length>400,c=by(image?'4e460004':'4e460003');if(c&&c.on)for(let i=0;i<b.length;i+=244){c.value=new DataView(b.slice(i,i+244).buffer);c.dispatchEvent(new Event('characteristicvaluechanged'))}});return{getPrimaryService:async s=>{T.svc=s;return{getCharacteristic:async u=>n(u)}}}}};return d}}});
})()"""
LAYOUT = """()=>{const W=document.documentElement.clientWidth,bad=[];if(document.documentElement.scrollWidth>W)bad.push('page scrolls sideways');
for(const e of document.querySelectorAll('main .view:not([hidden]) *, header *')){const r=e.getBoundingClientRect();if(!r.width||!r.height)continue;const cs=getComputedStyle(e);if(cs.clipPath!=='none')continue;if(r.right>W+1)bad.push('too wide: '+e.tagName+' '+e.className);
if((e.tagName==='BUTTON'||e.tagName==='SUMMARY'||(e.tagName==='A'&&!e.closest('p')))&&(r.height<44||r.width<44))bad.push('small target: '+e.textContent.trim().slice(0,20)+' '+Math.round(r.width)+'x'+Math.round(r.height));
if(!e.children.length&&e.scrollWidth>e.clientWidth+1&&cs.overflow!=='visible')bad.push('cut text: '+e.textContent.trim().slice(0,40))}return bad}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        c = await b.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True, bypass_csp=True); pg = await c.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        reqs = []; pg.on("request", lambda r: reqs.append(r.url) if not r.url.startswith(("file:", "data:", "blob:")) else None)
        await pg.goto(URL)
        # 1
        src = ROOT/"firmware/main/settings.cpp"
        if src.exists():
            fw = {m[0]: tuple(float(x.rstrip("f")) for x in m[1:]) for m in re.findall(r'[FI]\(\w+, "([\w.]+)", ([-\d.]+f?), ([-\d.]+f?), ([-\d.]+f?),', src.read_text())}
            js = {k: tuple(v) for k, v in (await pg.evaluate("Object.fromEntries(Object.entries(NF.SETTINGS).map(([k,s])=>[k,[s[3],s[4],s[5]]]))")).items()}
            diff = [k for k in set(fw) | set(js) if tuple(map(float, fw.get(k, ()))) != tuple(map(float, js.get(k, ())))]
            check("settings: names, ranges and defaults equal firmware/main/settings.cpp", not diff and len(fw) > 30, f"{len(fw)} settings {diff}")
        roll = float(re.search(r"roll_deg = ([\d.]+)", (ROOT/"sim/eye_render.h").read_text()).group(1)); check("camera roll equals sim/eye_render.h", await pg.evaluate("NF.CAM_ROLL") == roll, roll)
        # 2
        W = "firmware encoder"
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["g++", "-std=c++17", "-O1", f"-I{CORE}/include", str(HERE/"make_frames.cpp"), str(CORE/"src/nf_proto.cpp"), "-o", f"{d}/mk"], check=True)
            n = int(subprocess.run([f"{d}/mk", f"{d}/f.bin"], check=True, capture_output=True, text=True).stdout.split()[0]); raw = base64.b64encode(open(f"{d}/f.bin", "rb").read()).decode()
        r = await pg.evaluate("""raw=>{const u=Uint8Array.from(atob(raw),c=>c.charCodeAt(0)),M=[],X=[],d=new NF.Decoder(m=>M.push(m),t=>X.push(t));for(let i=0;i<u.length;i+=7)d.push(u.subarray(i,i+7));
          const im=M.filter(m=>m.type===2),px=[];for(const m of im.slice(0,-1))for(const v of m.data)px.push(v);let ok=px.length===4800;for(let i=0;i<px.length;i++)if(px[i]!==((i%7===0?0:i*31)&255))ok=false;
          const js=M.map(m=>m.seq);return{n:M.length,errors:d.errors,X,t:M[0],t2:M[1],e:{...im[0],data:0},ok,full:im[im.length-1].data.every(v=>v===255)&&im[im.length-1].data.length,dep:{mm:[...M.find(m=>m.type===3).mm],ok:[...M.find(m=>m.type===3).ok],col:M.find(m=>m.type===3).col},log:M.find(m=>m.type===4),cal:M.find(m=>m.type===5),rep:M.find(m=>m.type===6),js}}""", raw)
        t = r["t"]; near = lambda a, b: abs(a-b) < 1e-9
        check(W+", frames: all decoded, none damaged", r["n"] == n and r["errors"] == 0, f"{r['n']} of {n}")
        check(W+", frames: boot text before the first frame becomes console lines", r["X"] == ["ESP-ROM:esp32s3-20210327", "Build:Mar 27 2021"], r["X"])
        check(W+", telemetry: every field", near(t["az"], -12.34) and near(t["el"], 5.67) and near(t["col"], 3.51) and near(t["row"], -0.2) and near(t["verg"], 2.512) and t["tof"] is None and near(t["add"], 2.43) and near(t["cmd"], 2.4) and near(t["sigma"], 65.535) and near(t["bias"], -0.321)
              and near(t["posR"], 2.88) and near(t["posL"], -0.3) and t["slip"] == [0.001, -0.002, 32.767] and (t["event"], t["eyes"], t["source"], t["focus"]) == (1, 3, 1, 2) and t["confL"] == 1 and t["confR"] == 0 and (t["axR"], t["stR"], t["axL"], t["stL"]) == (2, 1, 2, 0) and t["flags"] == 49 and near(t["vbat"], 3.871) and t["cell"] == 255 and t["fps"] == 60 and r["t2"]["tof"] == 0)
        e = r["e"]; check(W+", eye picture: header, five parts, every pixel, and a longest frame of 0xFF", r["ok"] and r["full"] == 992 and near(e["px"], 160.5) and near(e["gy"], 114) and near(e["major"], 18.7) and near(e["angle"], -0.785) and e["w"] == 80 and e["h"] == 60, r["full"])
        D = r["dep"]; check(W+", depth map: both targets and status nibbles", D["mm"][0] == 300 and D["mm"][126] == 3450 and D["mm"][127] == 65472 and D["ok"][5] == (2 | 16) and near(D["col"], 3.5))
        check(W+", log, calibration, reply", r["log"]["text"] == "caf\u00e9, 25 \u00b0C" and r["log"]["level"] == 1 and near(r["cal"]["rmsDeg"], 1.18) and near(r["cal"]["rmsD"], 0.124) and r["cal"]["state"] == 3 and r["rep"]["ok"] and r["rep"]["text"].endswith("2.5"))
        check(W+", sequence numbers wrap", r["js"][:8] == [65530, 65531, 65532, 65533, 65534, 65535, 0, 1], r["js"][:8])
        # 2b
        if (CORE/"src/nf_fusion.cpp").exists() and (CORE/"src/nf_focus.cpp").exists():
            with tempfile.TemporaryDirectory() as d:
                subprocess.run(["g++", "-std=c++17", "-O1", f"-I{CORE}/include", f"-I{CORE}/src", str(HERE/"list_rule.cpp"), *map(str, (CORE/"src").glob("nf_*.cpp")), "-o", f"{d}/lr"], check=True)
                J = json.loads(subprocess.run([f"{d}/lr"], check=True, capture_output=True, text=True).stdout)
            r = await pg.evaluate("""J=>{const D={t:0,mm:new Uint16Array(128),ok:new Uint8Array(64)},ch=new NF.ListChain();NF.S.depth=D;let a=0,l=0,n=0,off=0;ch.e=null;let first=true;for(const s of J){if(s.mm)s.mm.forEach((v,i)=>{D.mm[2*i]=v;D.ok[i]=v?1:0});D.t=s.t;const T={t:s.t,col:s.c,row:s.r,tof:null},dep=NF.listDepth(T);if(s.ok){n++;a=Math.max(a,Math.abs(Math.max(0,NF.listFuse(s.v,dep))-s.add))}
              if(first&&s.ok){ch.e=Math.min(2.5,Math.max(0,NF.listFuse(s.v,dep)));ch.out=0;ch.last=s.t;first=false;if(Math.abs(ch.e)>0.2)ch.t0=s.t;continue}
              const L=ch.step(s.t,s.v,dep,s.e===1&&s.y===3);if(Math.abs(L-s.lens)>0.02)off++}NF.S.depth=null;return{n,a,off,total:J.length}}""", J)
            check("list rule: page and firmware give the same distance on 4000 random frames", r["n"] > 3000 and r["a"] < 2e-3, r); check("list rule: and the same lens target", r["off"] < 0.01*r["total"], f"{r['off']} frames differ by more than 0.02 D")
        # 3
        r = await pg.evaluate("""()=>{let bad=0,got=0,err=0,sent=0,hit=0;const rnd=n=>Math.random()*n|0;const S=[];const d=new NF.Decoder(m=>{got++;if(S.indexOf(m.text)<0)bad++},()=>{});for(let k=0;k<3000;k++){const s=String.fromCharCode(...Array.from({length:rnd(300)},()=>32+rnd(90)));S.push(s);const t=new TextEncoder().encode(s),b=new Uint8Array(9+t.length);b[0]=1;b[1]=4;b[2]=k;b[8]=2;b.set(t,9);let f=NF.encodeFrame(b);sent++;if(k%10===3){f=f.slice();const i=rnd(f.length-1);f[i]^=1+rnd(255);hit++}if(k%10===7){f=f.slice(rnd(f.length-1)+1);hit++}for(let i=0;i<f.length;){const n=1+rnd(64);d.push(f.subarray(i,i+n));i+=n}}return{sent,got,bad,hit,err:d.errors}}""")
        check("damaged stream: every good frame arrives, no wrong one gets through", r["bad"] == 0 and r["got"] >= r["sent"]-2*r["hit"] and r["got"] <= r["sent"]-r["hit"]+3, r)
        # 4
        await pg.evaluate(MOCK); await pg.click("#go-usb"); await pg.wait_for_function("NF.S.tele&&NF.S.setKnown&&NF.S.saved", timeout=15000)
        check("serial: asks for the Espressif USB device, 115200", await pg.evaluate("T.filter.filters[0].usbVendorId===0x303A&&T.open.baudRate===115200"))
        check("serial: says USB, not demo", await pg.inner_text("#link") in ("USB", "usb"), await pg.inner_text("#link"))
        check("serial: all settings read back from an answer of several frames", await pg.evaluate("Object.keys(NF.S.set).length") == len(js), await pg.evaluate("Object.keys(NF.S.set).length"))
        await pg.wait_for_function("NF.S.eye[0]&&NF.S.eye[0].show&&NF.S.eye[1]&&NF.S.eye[1].show&&NF.S.depth", timeout=8000); await pg.wait_for_timeout(1500)
        check("live: pictures, depth, no damaged frames", await pg.evaluate("NF.S.dec.errors===0&&NF.S.dec.frames>50"), await pg.evaluate("NF.S.dec.frames"))
        dist = await pg.inner_text("#dist"); check("live: distance is on the screen", re.match(r"(Far|\d+(\.\d)?\s*c?m)", dist), dist.replace("\n", " "))
        await pg.click('[data-mode="far"]'); await pg.wait_for_timeout(300); check("live: Far locks the lens", await pg.evaluate("T.g.mode") == "far"); await pg.click('[data-mode="auto"]')
        await pg.click('.tabs a[href="#tune"]'); await pg.wait_for_timeout(300); row = '.set[data-k="add.max"]'; await pg.click(row+' button:last-child'); await pg.wait_for_timeout(300)
        check("tune: plus sends the change", await pg.evaluate("T.g.set['add.max']") == 2.75 and "not saved" in (await pg.inner_text("#set-n")).lower(), await pg.inner_text("#set-n"))
        await pg.fill(row+' input', "9"); await pg.press(row+' input', "Enter"); await pg.wait_for_timeout(300); check("tune: a value out of range is refused and put back", await pg.input_value(row+' input') in ("2.75", "2.8") and await pg.evaluate("T.g.set['add.max']") == 2.75, await pg.input_value(row+' input'))
        await pg.click("#set-save"); await pg.wait_for_timeout(300); check("tune: save", await pg.evaluate("T.g.saved['add.max']") == 2.75 and await pg.is_disabled("#set-save"))
        await pg.click('[data-rule="list"]'); await pg.wait_for_timeout(300); check("tune: switch to the list's rule", await pg.evaluate("T.g.set['fuse.list']") == 1); await pg.click('[data-rule="ours"]'); await pg.wait_for_timeout(200)
        await pg.click('.tabs a[href="#calibrate"]'); await pg.click("#cal-go"); await pg.wait_for_timeout(600); await pg.click("#cal-now"); await pg.wait_for_function("NF.S.cal&&NF.S.cal.state===3", timeout=40000)
        check("calibrate: five looks to a stored result", "rms" in await pg.inner_text("#cal-g") and "Stored" in await pg.inner_text("#cal-say"), await pg.inner_text("#cal-say"))
        await pg.evaluate("NF.S.lens=0.2"); await pg.click('[data-lens="-0.05"]'); await pg.wait_for_function("Math.abs(T.g.pos[0]-0.18)<0.02", timeout=15000); await pg.click('[data-opt="far"]'); await pg.wait_for_function("Math.abs(T.g.pos[0]-3)<0.02", timeout=15000); await pg.wait_for_timeout(300); await pg.click('[data-opt="near"]'); await pg.wait_for_timeout(900)
        check("calibrate: two optics settings", "per dioptre" in await pg.inner_text("#cal-o"), await pg.inner_text("#op-res"))
        await pg.click('.tabs a[href="#bringup"]'); await pg.click('[data-test="selftest full"]'); await pg.wait_for_function("document.querySelectorAll('#st .st').length>=13", timeout=15000); check("bring-up: self-test table", await pg.locator("#st .st").count() == 14, await pg.inner_text("#st-h"))
        await pg.click('[data-grab="r"]'); await pg.wait_for_function("NF.S.grabbed", timeout=8000); check("bring-up: grab a picture, 160 x 120", await pg.evaluate("NF.S.grabbed.w===160&&NF.S.grabbed.h===120&&NF.S.grabbed.m.eye===1"))
        await pg.evaluate("NF.cmd('mode hold')"); await pg.evaluate("(async()=>{let p;do{p=T.g.pos[0];await new Promise(r=>setTimeout(r,150))}while(p!==T.g.pos[0])})()"); x0 = await pg.evaluate("T.g.pos[0]"); await pg.click('#jog-e [data-eye="r"]'); await pg.click('[data-jog="-800"]'); await pg.wait_for_timeout(1200); check("bring-up: jog moves the right lens by -0.125 mm", abs(await pg.evaluate("T.g.pos[0]")-x0+0.125) < 0.02, round(await pg.evaluate("T.g.pos[0]")-x0, 3))
        await pg.fill("#mm-in", "0.5"); check("bring-up: steps per mm", (await pg.inner_text("#mm-out")).startswith("800.0 full steps/mm. Gearbox 20.0 to 1"), await pg.inner_text("#mm-out"))
        await pg.click('[data-cmd="cam orient r"]'); await pg.wait_for_function("document.querySelector('#cam-say').textContent.includes('orientation 0')", timeout=8000); check("bring-up: which way up", True)
        await pg.fill("#line", "nonsense"); await pg.press("#line", "Enter"); await pg.wait_for_timeout(300); check("bring-up: console shows a refusal", "no command `nonsense`" in await pg.inner_text("#con"))
        await pg.evaluate("""(()=>{const l=T.g.line.bind(T.g),r=T.g.reply.bind(T.g);T.g.line=s=>s.trim()==='get new.thing'?r(1,'new.thing = 7 (0 to 9, default 5): something only newer firmware has'):l(s);T.g.reply=(o,s)=>r(o,s.replace('* changed.','new.thing = 7 *\\n* changed.'))})()"""); await pg.click('.tabs a[href="#tune"]'); await pg.evaluate("document.querySelector('#set-def').click()")
        await pg.wait_for_selector('.set[data-k="new.thing"]', state="attached", timeout=15000); check("tune: a setting this page has never heard of explains itself", "only newer firmware" in await pg.text_content('.set[data-k="new.thing"]'))
        # 6
        await pg.evaluate("NF.cmd('mode auto')"); await pg.click('.tabs a[href="#record"]'); await pg.click("#rec"); await pg.wait_for_timeout(1500); await pg.fill("#mark", "phone, now"); await pg.click("#mark-go"); await pg.wait_for_timeout(2500); await pg.click("#rec")
        async with pg.expect_download() as d: await pg.click("#rec-dl")
        path = await (await d.value).path(); csv = open(path).read(); lines = [l for l in csv.split("\n") if l and l[0] != "#"]
        check("record: CSV with telemetry, depth and the mark", len(lines) > 60 and len(lines[0].split(",")) == 93 and all(len(l.split(",")) == 93 for l in lines) and "phone  now" in csv and any(l.split(",")[60] for l in lines[1:]), f"{len(lines)-1} lines")
        n0 = await pg.evaluate("NF.S.dec.errors"); await pg.evaluate("T.unplug()"); await pg.wait_for_timeout(300)
        check("serial: cable pulled out is noticed", await pg.is_visible("#v-start") and await pg.is_visible("#start-err") and not await pg.is_visible("#stop"), await pg.inner_text("#start-err")); check("serial: no damaged frame in the whole session", n0 == 0)
        await pg.set_input_files("#file", {"name": "log.csv", "mimeType": "text/csv", "buffer": csv.encode()}); await pg.wait_for_function("NF.S.kind==='replay'&&NF.S.tele&&NF.S.depth", timeout=5000)
        want = lines[-1].split(","); await pg.wait_for_function(f"NF.S.tele.t==={want[0]}", timeout=15000)
        check("replay: plays to the end, numbers equal the file", await pg.evaluate(f"Math.abs(NF.S.tele.add-({want[7]}))<1e-9&&Math.abs(NF.S.tele.posR-({want[11]}))<1e-9") and (await pg.inner_text("#link")).lower() == "replay")
        await pg.set_input_files("#file", {"name": "x.csv", "mimeType": "text/csv", "buffer": b"a,b\n1,2\n"}); await pg.wait_for_timeout(200); check("replay: a foreign file is refused in words", "not a Near Far recording" in await pg.text_content("#start-err")); await pg.click("#stop")
        # 5
        await pg.evaluate("T.g=null;T.dead=false;document.querySelector('#go-ble').disabled=false"); await pg.click("#go-ble"); await pg.wait_for_function("NF.S.kind==='ble'&&NF.S.tele&&NF.S.setKnown&&NF.S.eye[0]&&NF.S.eye[0].show", timeout=20000)
        check("bluetooth: service, telemetry and pictures on separate characteristics", await pg.evaluate("T.svc==='4e460001-4e65-6172-2046-617200000000'&&NF.S.dec.errors===0&&NF.S.dec.frames>10")); check("bluetooth: pictures are slowed to 2 a second", await pg.evaluate("T.lines.some(l=>l==='stream eye both 2 4')")); await pg.click("#stop")
        check("no request left the page", not reqs, reqs); check("no script error", not errs, errs[:3]); await c.close()
        # 7
        for w, h in ((390, 844), (1440, 900)):
            c = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 500 else 1, is_mobile=w < 500, has_touch=w < 500); pg = await c.new_page(); await pg.goto(URL+"#demo"); await pg.wait_for_selector("#v-live:not([hidden])"); await pg.wait_for_timeout(8000 if SHOTS else 1500)
            for v in ("live", "calibrate", "tune", "bringup", "record", "start"):
                await pg.evaluate(f"location.hash='#{v}'"); await pg.wait_for_timeout(700)
                if v == "tune": await pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
                if v == "bringup": await pg.click('[data-test="selftest"]'); await pg.wait_for_timeout(500)
                bad = await pg.evaluate(LAYOUT); demo = (await pg.inner_text("#link")).lower() == "demo data" and await pg.is_visible("#link")
                check(f"layout {w} px, {v}: nothing cut, wide or small; says demo data", not bad and demo, bad[:4] or "")
                if SHOTS: SHOTS.mkdir(parents=True, exist_ok=True); await pg.evaluate("document.querySelectorAll('details').forEach((d,i)=>d.open=i===0)"); await pg.wait_for_timeout(300); await pg.screenshot(path=str(SHOTS/f"{v}_{w}.png"), full_page=w > 500)
            await c.close()
        await b.close()
    bad = [n for n, ok in res if not ok]; print(f"\n{len(res)-len(bad)} of {len(res)} passed"); sys.exit(1 if bad else 0)
asyncio.run(main())
