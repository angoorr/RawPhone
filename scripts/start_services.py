"""Run both web interfaces and the finite model installer."""
import base64
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from urllib.request import Request, urlopen

ROOT = Path("/opt/ComfyUI")
SHARE = Path("/usr/local/share/runpod")
HERE = Path(__file__).parent


def credential(name):
    value = os.environ.get(name, "")
    if not value.strip() or value.startswith("{{") or "\n" in value or "\r" in value:
        raise RuntimeError(f"Set {name} to a resolved RunPod secret")
    return value


def gateway_config(password):
    result = subprocess.run(["caddy", "hash-password"], input=password+"\n",
                            capture_output=True, text=True, check=True)
    hashed = result.stdout.strip()
    if not hashed.startswith("$2"):
        raise RuntimeError("Caddy did not return a bcrypt hash")
    cfg = Path("/run/rawphone.Caddyfile")
    fd = os.open(cfg, os.O_WRONLY | os.O_TRUNC | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as out:
        out.write("""{
    admin off
    auto_https off
}
:8188 {
    basic_auth {
        comfy """ + hashed + """
    }
    reverse_proxy 127.0.0.1:8189 {
        header_up -Authorization
    }
}
""")
    return cfg


def jupyter_command():
    return ["/opt/jupyter/bin/jupyter-lab", "--no-browser", "--allow-root",
            "--ServerApp.ip=0.0.0.0", "--ServerApp.port=8888", "--ServerApp.port_retries=0",
            "--ServerApp.allow_remote_access=True", "--ServerApp.log_level=WARN",
            "--ServerApp.extra_services=jupyter_entry", f"--ServerApp.root_dir={ROOT}"]


def discovered(info, assets):
    loaders = {
        "diffusion_models": ("UNETLoader", "unet_name"),
        "text_encoders": ("CLIPLoader", "clip_name"),
        "vae": ("VAELoader", "vae_name"),
        "upscale_models": ("UpscaleModelLoader", "model_name"),
        "loras": ("RawPhoneLoRAStack", "snapshot_v2"),
    }
    for row in assets:
        folder, name = row["destination"].split("/", 1)
        cls, field = loaders[folder]
        options = info[cls]["input"]["required"][field]
        if name not in (options[0] if isinstance(options[0], list) else options[1]["options"]):
            return False
    return True


def serve(cpu=False, fixtures=False):
    jupyter = credential("JUPYTER_PASSWORD")
    comfy = credential("COMFYUI_PASSWORD")
    cfg = gateway_config(comfy)
    app_env = {k:v for k,v in os.environ.items()
               if k not in ("HF_TOKEN", "CIVITAI_TOKEN", "CHARACTER_LORA_URL", "JUPYTER_PASSWORD", "COMFYUI_PASSWORD")}
    model_env = {k:v for k,v in os.environ.items() if k not in ("JUPYTER_PASSWORD", "COMFYUI_PASSWORD")}
    commands = [
        ("comfy", [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8189", *(["--cpu"] if cpu else [])], app_env),
        ("gateway", ["caddy", "run", "--config", str(cfg), "--adapter", "caddyfile"], app_env),
        ("jupyter", jupyter_command(), {**app_env, "JUPYTER_TOKEN": jupyter}),
    ]
    if not fixtures:
        commands.append(("models", [sys.executable, str(HERE/"setup_models.py")], model_env))
    stopped = False
    def stop(*_):
        nonlocal stopped
        stopped = True
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, stop)
    processes = {}
    state = Path("/run/rawphone-status.json")
    started = time.monotonic()
    assets = json.loads((SHARE/"assets.lock.json").read_text())
    model_status = "fixtures" if fixtures else "running"
    previous = None
    try:
        for key,args,env in commands:
            processes[key] = subprocess.Popen(args, cwd=ROOT, env=env, start_new_session=True)
        while not stopped:
            for key,proc in list(processes.items()):
                code = proc.poll()
                if code is None:
                    continue
                if key != "models":
                    raise RuntimeError(f"{key} exited with status {code}")
                del processes[key]
                model_status = "verified" if code == 0 else "failed"
                if code:
                    print("Model install failed. Both web services remain available.", flush=True)
            c_ready = j_ready = choices = False
            try:
                auth = base64.b64encode(("comfy:"+comfy).encode()).decode()
                with urlopen(Request("http://127.0.0.1:8188/object_info",headers={"Authorization":"Basic "+auth}), timeout=2) as response:
                    info = json.load(response)
                    node_ids = {n["type"] for n in json.loads((SHARE/"nodes.json").read_text()) if n["kind"]=="backend"}
                    c_ready = node_ids.issubset(info)
                    configured = list(assets)
                    if os.getenv("CHARACTER_LORA_URL") and model_status == "verified":
                        name = json.loads((ROOT/".model-staging/character-selection.json").read_text())
                        configured.append({"destination":name})
                    choices = c_ready and discovered(info,configured)
            except (OSError, ValueError, KeyError):
                pass
            try:
                with urlopen(Request("http://127.0.0.1:8888/api/status",headers={"Authorization":"token "+jupyter}), timeout=2) as response:
                    j_ready = "kernels" in json.load(response)
            except (OSError, ValueError):
                pass
            status = dict(comfy=c_ready,jupyter=j_ready,models=model_status,choices=choices,
                          local_ready=c_ready and j_ready and choices and model_status=="verified")
            if status != previous:
                tmp = state.with_suffix(".tmp")
                tmp.write_text(json.dumps(status)+"\n")
                tmp.replace(state)
                print(f"Startup +{time.monotonic()-started:.1f}s {status}",flush=True)
                previous = status
            time.sleep(2)
    finally:
        state.unlink(missing_ok=True)
        for sig in (signal.SIGTERM, signal.SIGKILL):
            for proc in processes.values():
                try:
                    os.killpg(proc.pid, sig)
                except ProcessLookupError:
                    pass
            if sig == signal.SIGTERM:
                deadline = time.monotonic()+8
                for proc in processes.values():
                    try:
                        proc.wait(timeout=max(0, deadline-time.monotonic()))
                    except subprocess.TimeoutExpired:
                        break
        for proc in processes.values():
            proc.wait()

if __name__ == "__main__":
    serve(cpu="--cpu-fixtures" in sys.argv,fixtures="--cpu-fixtures" in sys.argv)

