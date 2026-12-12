"""Run isolated CPU preflight. Only a complete successful result permits production."""
import base64
import hashlib
from importlib.metadata import distribution
import json
import os
import re
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from evidence import identity
from start_services import COMFY_USERNAME, EDITOR_PATH, ROOT, SHARE, discovered

READY = """() => window.app?.rootGraph === window.graph && !!window.graph
 && app.extensionManager?.workflow?.tabsRestored === true
 && app.extensionManager?.spinner === false
 && !!app.extensionManager?.workflow?.activeWorkflow
 && typeof app.canvas?.setGraph === 'function' && typeof app.loadGraphData === 'function'
 && !!window.LiteGraph?.registered_node_types?.RawPhoneSocialExport
 && !!window.LiteGraph?.registered_node_types?.["Power Lora Loader (rgthree)"]"""
URL = "http://127.0.0.1:8188"
source = ROOT/"user/default/workflows/Original.json"
report = Path(sys.argv[1])
gates = {f"V{i:02}":"NOT_RUN" for i in range(1,9)}
stage = "setup"

FRONTEND_VERSION = "1.61.13"
CI_EDITOR_SETTINGS = {
    "Comfy.InstalledVersion": FRONTEND_VERSION,
    "Comfy.TutorialCompleted": True,
    "Comfy.Templates.HasOpenedLibrary": True,
}


# The pinned frontend restores its bundled Z-Image starter graph before import.
# Give that disposable graph the same filename-only fixtures as the shipped graph.
CI_STARTER_MODEL_FIXTURES = (
    "diffusion_models/z_image_turbo_bf16.safetensors",
    "text_encoders/qwen_3_4b.safetensors",
    "vae/ae.safetensors",
)


def prepare_model_fixtures(models, assets):
    for relative in (*CI_STARTER_MODEL_FIXTURES, *(asset["destination"] for asset in assets)):
        target = models / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.touch()


def prepare_editor_profile(profile):
    """Start the workflow test with a known post-onboarding editor profile."""
    (profile/"subgraphs").mkdir(exist_ok=True)
    (profile/"comfy.templates.json").write_text("[]", encoding="utf-8")
    (profile/"comfy.settings.json").write_text(
        json.dumps(CI_EDITOR_SETTINGS)+"\n", encoding="utf-8"
    )


def verify_editor_profile(settings):
    for key, expected in CI_EDITOR_SETTINGS.items():
        actual = settings.get(key)
        if type(actual) is not type(expected) or actual != expected:
            raise AssertionError(f"ComfyUI did not load the expected CI setting {key}")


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


class BrowserDiagnosticsError(AssertionError):
    def __init__(self, events):
        super().__init__("Unexpected browser activity")
        self.events = events


FOLDER_PATHS = "/internal/folder_paths"


def single_canceled_get(events):
    if len(events) != 1:
        return False
    event = events[0]
    return (
        event["kind"] == "request failed"
        and event["network_error"] == "net::ERR_ABORTED"
        and event["method"] == "GET"
        and not event["navigation"]
    )


def superseded_folder_scan(events):
    return (
        single_canceled_get(events)
        and events[0]["path"] == FOLDER_PATHS
        and events[0]["resource_type"] == "xhr"
        and events[0]["stage"].endswith(("workflow import", "active workflow tab"))
    )


def isolated_cancel(events):
    return (
        single_canceled_get(events)
        and events[0]["path"] is None
        and events[0]["resource_type"] in ("fetch", "xhr", "image", "other")
    )


def inspect_with_replay(browser, workflow, label):
    try:
        return inspect(browser, workflow, label)
    except BrowserDiagnosticsError as error:
        if not isolated_cancel(error.events):
            raise
        print(f"{label} observed one canceled GET. Replaying once in a fresh browser context.", flush=True)
        return inspect(browser, workflow, label, evidence_suffix="-retry")


def inspect(browser, doc, label, evidence_suffix=""):
    global stage
    from playwright.sync_api import expect
    credentials = {"username":COMFY_USERNAME,"password":comfy} if comfy is not None else None
    with browser.new_context(http_credentials=credentials, service_workers="block") as session:
        page = session.new_page()
        # Exercise Chromium's native authentication challenge. HTTP request interception
        # does not populate the credentials Chromium reuses for the WebSocket upgrade.
        errors = []
        challenges = []
        sockets = {}
        upgrades = []
        startup_folder_requests = set()
        folder_paths_rechecked = False
        cdp = session.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.on("Network.webSocketCreated",lambda event:sockets.update({event["requestId"]:event["url"]}))
        def handshake(event):
            socket = urlsplit(sockets.get(event["requestId"],""))
            if socket.netloc == urlsplit(URL).netloc and socket.path == "/ws":
                upgrades.append(event["response"]["status"])
        cdp.on("Network.webSocketHandshakeResponseReceived",handshake)
        def record(kind, url="", status=None):
            path = urlsplit(url).path
            # Distinguish reviewed local routes without exposing query strings or user-data paths.
            is_local = urlsplit(url).netloc == urlsplit(URL).netloc
            if not is_local:
                path = None
            elif path.startswith(("/api/userdata/", "/userdata/")):
                path = "/api/userdata/<file>"
            elif path == FOLDER_PATHS:
                pass
            elif path.startswith("/internal/"):
                path = "/internal/<route>"
            elif path.startswith(("/api/", "/assets/", "/extensions/", "/scripts/", "/rgthree/api/")):
                if not re.fullmatch(r"/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]*", path):
                    path = "/<local editor resource>"
            elif path not in ("/", "/object_info", "/ws", "/extensions", "/settings", "/prompt", "/queue"):
                path = None
            errors.append({"kind":kind,"path":path,"status":status})
        page.on("pageerror", lambda error:record("page exception"))
        def http_response(response):
            if response.status < 400:
                return
            if (stage.endswith("browser navigation") and response.status == 401
                and response.url == URL+EDITOR_PATH and response.request.is_navigation_request()
                and response.headers.get("www-authenticate","").lower().startswith("basic ")):
                challenges.append(401)
                return
            record("HTTP response",response.url,response.status)
        page.on("response",http_response)
        def request_failed(request):
            record("request failed", request.url)
            reason = request.failure or ""
            errors[-1]["network_error"] = reason if re.fullmatch(r"net::ERR_[A-Z0-9_]+", reason) else None
            errors[-1]["method"] = request.method
            errors[-1]["resource_type"] = request.resource_type
            errors[-1]["navigation"] = request.is_navigation_request()
            errors[-1]["origin"] = (
                "local" if urlsplit(request.url).netloc == urlsplit(URL).netloc
                else "external" if urlsplit(request.url).scheme in ("http", "https") else "inline"
            )
            errors[-1]["stage"] = stage
        def track_folder_paths(request):
            if urlsplit(request.url).netloc == urlsplit(URL).netloc and urlsplit(request.url).path == FOLDER_PATHS:
                startup_folder_requests.add(request)

        page.on("request", track_folder_paths)
        page.on("requestfinished", lambda request: startup_folder_requests.discard(request))
        page.on("requestfailed", lambda request: startup_folder_requests.discard(request))
        page.on("requestfailed", request_failed)
        page.on("console", lambda msg:record("console error",msg.location.get("url",""))
                if msg.type=="error" else None)
        page.add_init_script("window.rejections=[]; addEventListener('unhandledrejection',e=>rejections.push(String(e.reason?.stack||e.reason)))")
        try:
            stage=f"{label}: browser navigation"
            response = page.goto(URL+"/")
            assert response and response.status==200, "Landing page did not return HTTP 200"
            with page.expect_navigation(url=URL+EDITOR_PATH) as navigation:
                page.get_by_role("link",name="ComfyUI",exact=True).click()
            assert navigation.value.status==200 and navigation.value.url==URL+EDITOR_PATH, "Protected editor did not open"
            assert len(challenges)<=1, "Unexpected repeated authentication challenges"
            stage=f"{label}: editor readiness"
            page.wait_for_function(READY, timeout=120000)
            stage=f"{label}: startup model scan"
            deadline = time.monotonic() + 15
            while startup_folder_requests and time.monotonic() < deadline:
                page.wait_for_timeout(50)
            assert not startup_folder_requests, "Startup folder-path lookup did not finish"
            stage=f"{label}: workflow import"
            assert page.evaluate("async ([doc,name])=>await app.loadGraphData(doc,true,true,name)", [doc,label]) is not False
            stage=f"{label}: active workflow tab"
            page.wait_for_function("""name => app.canvas.graph===app.rootGraph &&
                app.extensionManager?.workflow?.activeWorkflow?.path?.includes(name)""",arg=label)
            expect(page.get_by_text("Missing Node Types",exact=True)).not_to_be_visible()
            stage=f"{label}: graph export"
            graph = page.evaluate("""async()=>{ const result=await app.graphToPrompt();
                return {...result, presentation:app.rootGraph._nodes.map(n=>({id:n.id,title:n.title,pos:Array.from(n.pos),size:Array.from(n.size)}))}; }""")
            # Save the export before checking browser diagnostics so a late error cannot hide it.
            (report / ("initial.json" if label == "RawPhone" else "reopened.json")).write_text(json.dumps(graph))
            stage=f"{label}: authenticated WebSocket"
            # Wait for the actual editor connection, before the context closes.
            deadline=time.monotonic()+10
            while 101 not in upgrades and time.monotonic()<deadline:
                page.wait_for_timeout(100)
            assert 101 in upgrades, "ComfyUI WebSocket did not authenticate"
            stage=f"{label}: browser diagnostics"
            for _ in page.evaluate("window.rejections || []"):
                record("unhandled promise rejection")
            if superseded_folder_scan(errors):
                stage=f"{label}: folder-path lookup recheck"
                # A replaced missing-model scan aborts its XHR. Prove this API still works
                # in the actual browser context before treating the cancellation as benign.
                folder_paths_rechecked = page.evaluate("""async path => {
                    const response = await fetch(path, {cache:'no-store', signal:AbortSignal.timeout(5000)});
                    if (!response.ok) return false;
                    const folders = await response.json();
                    return ['diffusion_models','text_encoders','vae','loras','upscale_models']
                        .every(key => Array.isArray(folders[key]) && folders[key].length > 0);
                }""", FOLDER_PATHS)
                assert folder_paths_rechecked, "Recheck did not return the expected model folders"
                for _ in page.evaluate("window.rejections || []"):
                    record("unhandled promise rejection")
            if len(errors) > int(folder_paths_rechecked):
                raise BrowserDiagnosticsError(errors.copy())
            return graph
        finally:
            (report/(label+evidence_suffix+"-browser.json")).write_text(json.dumps({"events":errors,"basic_challenges":challenges,"websocket_status":upgrades,
                "folder_paths_rechecked":folder_paths_rechecked},indent=2))


def compare(original, current, label):
    global stage
    from rawphone_contract import check_presentation, check_prompt, representation_differences
    from workflow_export import raw_differences
    stage=f"{label}: persisted workflow representation"
    differences = representation_differences(original,current["workflow"])
    (report/f"{label}-diff.json").write_text(json.dumps({
        "raw":raw_differences(original,current["workflow"]),
        "unexplained":differences,
    },indent=2))
    assert not differences, "Unexpected persisted representation changes"
    gates["V02"]="PASS"
    # The strict representation check, including all positional ports and link endpoints,
    # simultaneously proves topology and saved named and positional widget values.
    gates["V03"]=gates["V04"]="PASS"
    stage=f"{label}: compiled API prompt"
    check_prompt(original,current["output"])
    gates["V05"]="PASS"
    stage=f"{label}: live layout"
    check_presentation(original,current["presentation"])
    gates["V06"]="PASS"


def run():
    global stage, comfy
    from playwright.sync_api import sync_playwright
    original = json.loads(source.read_bytes())
    expected = json.loads((SHARE/"graph-audit.json").read_text())["sha256"]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
    gates["V01"]="PASS"
    prepare_editor_profile(source.parent.parent)
    prepare_model_fixtures(ROOT/"models", json.loads((SHARE/"assets.lock.json").read_text()))
    comfy,jupyter=secrets.token_urlsafe(32),secrets.token_urlsafe(32)+"+&/="
    proc = subprocess.Popen([sys.executable,str(Path(__file__).with_name("start_services.py")),"--cpu-fixtures"],
                            env={**os.environ,"COMFYUI_PUBLIC":"0","COMFYUI_PASSWORD":comfy,"JUPYTER_PASSWORD":jupyter})
    try:
        stage="authenticated services"
        auth = {"Authorization":"Basic "+base64.b64encode((COMFY_USERNAME+":"+comfy).encode()).decode()}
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
        assert b"ComfyUI</a>" in read(URL+"/?token=fixture-unused")
        deny(URL+EDITOR_PATH)
        deny(URL+"/object_info")
        deny(URL+"/ws")
        deny("http://127.0.0.1:8888/api/status")
        assert b"jupyter-config-data" in read("http://127.0.0.1:8888/lab",{"Authorization":"token "+jupyter})
        assert read(URL+"/api/userdata/workflows%2FOriginal.json",auth)==source.read_bytes()
        assert all(n["type"] in data for n in json.loads((SHARE/"nodes.json").read_text()) if n["kind"]=="backend")
        assert discovered(data,json.loads((SHARE/"assets.lock.json").read_text()))
        stage="disposable editor profile"
        verify_editor_profile(json.loads(read(URL+"/api/settings", auth)))
        stage="editor import, export and reopen"
        frontend = distribution("comfyui-frontend-package")
        assert frontend.version==FRONTEND_VERSION
        bundle = Path(frontend.locate_file("comfyui_frontend_package/static/assets"))
        evidence["frontend"] = {"version":frontend.version,"bundles":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in bundle.glob("index-*.js")}}
        from rawphone_contract import BUNDLE_SHA256
        assert evidence["frontend"]["bundles"] == {"index-BmHD7cv_.js": BUNDLE_SHA256}, "Frontend bundle changed"
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox","--disable-dev-shm-usage"])
            first=inspect_with_replay(browser,original,"RawPhone")
            compare(original,first,"initial")
            second=inspect_with_replay(browser,first["workflow"],"RawPhoneReopened")
            compare(original,second,"reopened")
            assert second["output"]==first["output"]
            (report/"api-smoke.json").write_text(json.dumps(first["output"]))
            gates["V07"]="PASS"
            browser.close()
        assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
        gates["V08"]="PASS"
    finally:
        proc.terminate()
        proc.wait(timeout=15)

evidence = {}

def main():
    code=1
    error=None
    try:
        run()
        code=0
    except Exception as exc:
        # Export only source locations, never exception arguments which can contain workflow data.
        import traceback
        error=type(exc).__name__
        evidence["frames"] = [{"file":Path(f.filename).name,"line":f.lineno,"function":f.name}
                              for f in traceback.extract_tb(exc.__traceback__)]
        where=evidence["frames"][-1]
        print(f"Preflight failed at {stage}: {error} ({where['file']}:{where['line']} in {where['function']})",flush=True)
    (report/"status").write_text(f"{code}\n")
    (report/"result.json").write_text(json.dumps(dict(status="PASS" if code==0 else "FAIL",run=sys.argv[2],
        inputs=identity(),failing_stage=None if code==0 else stage,exception=error,gates=gates,**evidence),indent=2))


if __name__ == "__main__":
    main()
