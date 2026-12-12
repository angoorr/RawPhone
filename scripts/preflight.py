"""Run isolated CPU preflight. Only a complete successful result permits production."""
import base64
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from evidence import identity
from start_services import ROOT, SHARE, discovered

READY = """() => window.app?.rootGraph === window.graph && !!window.graph
 && typeof app.canvas?.setGraph === 'function' && typeof app.loadGraphData === 'function'
 && !!window.LiteGraph?.registered_node_types?.RawPhoneSocialExport"""
URL = "http://127.0.0.1:8188"
source = ROOT/"user/default/workflows/Original.json"
report = Path(sys.argv[1])
gates = {f"V{i:02}":"NOT_RUN" for i in range(1,9)}
stage = "setup"


def read(url, headers=None):
    with urlopen(Request(url, headers=headers or {}), timeout=10) as r:
        return r.read()


def deny(url):
    try:
        read(url)
    except HTTPError as e:
        assert e.code in (401,403)
        return
    raise AssertionError("Protected route did not deny anonymous request")


def topology(doc):
    nodes = {}
    for n in doc["nodes"]:
        assert n["id"] not in nodes
        nodes[n["id"]] = n
    links = {}
    for row in doc["links"]:
        i, origin, out, target, inp, typ = row
        assert i not in links
        a,b = nodes[origin]["outputs"][out],nodes[target]["inputs"][inp]
        assert i in a["links"] and b["link"] == i
        links[i] = [origin,a["name"],target,b["name"],typ]
    return {i:n["type"] for i,n in nodes.items()},links


def inspect(browser, doc, label):
    from playwright.sync_api import expect
    with browser.new_context(http_credentials={"username":"comfy","password":comfy}, service_workers="block") as session:
        page = session.new_page()
        auth = "Basic "+base64.b64encode(("comfy:"+comfy).encode()).decode()
        page.route(URL+"/**",lambda route:route.continue_(headers={**route.request.headers,"Authorization":auth}))
        errors = []
        page.on("pageerror", lambda error:errors.append(str(error)))
        page.on("response", lambda r:errors.append(f"HTTP {r.status} {r.url.split('?')[0]}") if r.status >= 400 else None)
        page.on("requestfailed", lambda r:errors.append(f"Request failed {r.url.split('?')[0]} {r.failure}"))
        page.on("console", lambda msg:errors.append(msg.text) if msg.type=="error" else None)
        page.add_init_script("window.rejections=[]; addEventListener('unhandledrejection',e=>rejections.push(String(e.reason?.stack||e.reason)))")
        try:
            page.goto(URL+"/")
            page.wait_for_function(READY, timeout=120000)
            assert page.evaluate("async ([doc,name])=>await app.loadGraphData(doc,true,true,name)", [doc,label]) is not False
            page.wait_for_function("""name => app.canvas.graph===app.rootGraph &&
                app.extensionManager?.workflow?.activeWorkflow?.path?.includes(name)""",arg=label)
            expect(page.get_by_text("Missing Node Types",exact=True)).not_to_be_visible()
            return page.evaluate("""async()=>{ const result=await app.graphToPrompt();
                return {...result, presentation:app.rootGraph._nodes.map(n=>({id:n.id,title:n.title,pos:Array.from(n.pos),size:Array.from(n.size)}))}; }""")
        finally:
            errors.extend(page.evaluate("window.rejections || []"))
            # Preserve evidence within the private CI artifact. No credential or token is included.
            (report/(label+"-browser.json")).write_text(json.dumps(errors,indent=2))
            if errors and sys.exc_info()[0] is None:
                raise AssertionError("Unexpected browser errors")


def compare(original, current):
    a,b = ({n["id"]:n for n in d["nodes"]} for d in (original,current["workflow"]))
    assert topology(original) == topology(current["workflow"]), "Graph topology changed"
    assert set(a) == set(b)
    for i,node in a.items():
        saved = b[i]
        for field in ("mode","properties","flags"):
            assert all(saved.get(field,{}).get(k)==v for k,v in node.get(field,{}).items()) if isinstance(node.get(field),dict) else saved.get(field,0)==node.get(field,0),(i,field)
        assert saved.get("widgets_values",[]) == node.get("widgets_values",[]), (i,"widget values")
    live = {n["id"]:n for n in current["presentation"]}
    for i,node in a.items():
        for field in ("pos","size"):
            assert live[i][field] == node[field], (i,field)
        if "title" in node:
            assert live[i]["title"] == node["title"], (i,"title")
    out = current["output"]
    checks = {
        "1":{"unet_name":"rawgirlKrea2_v20Fp8.safetensors","weight_dtype":"default"},
        "2":{"clip_name":"qwen3vl_4b_fp8_scaled.safetensors","type":"krea2","device":"default"},
        "10":{"seed":314159,"steps":8,"cfg":1,"sampler_name":"euler","scheduler":"simple","denoise":1},
        "11":{"vae_name":"qwen_image_vae.safetensors"},
        "14":{"model_name":"RealESRGAN_x2plus.pth"},
        "17":{"mode":"AI 2x"},
    }
    assert out["19"]["class_type"]=="RawPhoneSocialExport"
    for i,items in checks.items():
        for key,value in items.items():
            assert out[i]["inputs"].get(key) == value, (i,key)
    for i, origin, _, target, slot, _ in original["links"]:
        input_name = a[target]["inputs"][slot]["name"]
        assert str(target) in out and input_name in out[str(target)] and str(out[str(target)]["inputs"][input_name][0])==str(origin),(i,"prompt link")


def run():
    global stage, comfy
    from playwright.sync_api import sync_playwright
    original = json.loads(source.read_bytes())
    expected = json.loads((SHARE/"graph-audit.json").read_text())["sha256"]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
    gates["V01"]="PASS"
    profile = source.parent.parent
    (profile/"subgraphs").mkdir(exist_ok=True)
    (profile/"comfy.templates.json").write_text("[]")
    for asset in json.loads((SHARE/"assets.lock.json").read_text()):
        target = ROOT/"models"/asset["destination"]
        target.parent.mkdir(parents=True,exist_ok=True)
        target.touch()
    comfy,jupyter=secrets.token_urlsafe(32),secrets.token_urlsafe(32)+"+&/="
    proc = subprocess.Popen([sys.executable,str(Path(__file__).with_name("start_services.py")),"--cpu-fixtures"],
                            env={**os.environ,"COMFYUI_PASSWORD":comfy,"JUPYTER_PASSWORD":jupyter})
    try:
        stage="authenticated services"
        auth = {"Authorization":"Basic "+base64.b64encode(("comfy:"+comfy).encode()).decode()}
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("Service supervisor exited")
            try:
                data=json.loads(read(URL+"/object_info",auth))
                status=json.loads(read("http://127.0.0.1:8888/api/status?"+urlencode({"token":jupyter}),
                                       {"Host":"fixture-8888.proxy.runpod.net","X-Forwarded-Proto":"https"}))
                break
            except OSError:
                time.sleep(2)
        else:
            raise RuntimeError("Authenticated service startup timed out")
        assert "kernels" in status
        deny(URL+"/object_info")
        deny("http://127.0.0.1:8888/api/status")
        assert b"jupyter-config-data" in read("http://127.0.0.1:8888/lab",{"Authorization":"token "+jupyter})
        assert read(URL+"/api/userdata/workflows%2FOriginal.json",auth)==source.read_bytes()
        assert all(n["type"] in data for n in json.loads((SHARE/"nodes.json").read_text()) if n["kind"]=="backend")
        assert discovered(data,json.loads((SHARE/"assets.lock.json").read_text()))
        stage="editor import, export and reopen"
        frontend = distribution("comfyui-frontend-package")
        assert frontend.version=="1.61.13"
        bundle = Path(frontend.locate_file("comfyui_frontend_package/static/assets"))
        evidence["frontend"] = {"version":frontend.version,"bundles":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in bundle.glob("index-*.js")}}
        assert evidence["frontend"]["bundles"]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox","--disable-dev-shm-usage"])
            first=inspect(browser,original,"RawPhone")
            (report/"initial.json").write_text(json.dumps(first))
            compare(original,first)
            for gate in ("V03","V04","V05","V06"):
                gates[gate]="PASS"
            # Unknown frontend representation differences remain reviewable and fail closed.
            from workflow_export import check_export
            from workflow_export import expected_export, raw_differences
            (report/"initial-diff.json").write_text(json.dumps(raw_differences(expected_export(original), first["workflow"])))
            check_export(original,first["workflow"])
            gates["V02"]="PASS"
            second=inspect(browser,first["workflow"],"RawPhoneReopened")
            (report/"reopened.json").write_text(json.dumps(second))
            compare(original,second)
            assert second["output"]==first["output"]
            (report/"api-smoke.json").write_text(json.dumps(first["output"]))
            gates["V07"]="PASS"
            browser.close()
        assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
        gates["V08"]="PASS"
    finally:
        proc.terminate()
        proc.wait(timeout=15)

code=1
error=None
evidence={}
try:
    run()
    code=0
except Exception as exc:
    # Only the exception name is exported automatically. Graph/browser dumps are private CI evidence.
    error=type(exc).__name__
    print(f"Preflight failed at {stage}: {error}",flush=True)
(report/"status").write_text(f"{code}\n")
(report/"result.json").write_text(json.dumps(dict(status="PASS" if code==0 else "FAIL",run=sys.argv[2],
    inputs=identity(),failing_stage=None if code==0 else stage,exception=error,gates=gates,**evidence),indent=2))
