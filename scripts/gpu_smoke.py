"""Run inside a deployed, locally ready Pod to exercise the real immutable workflow."""
import base64
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.request import Request, urlopen
import uuid

from start_services import COMFY_USERNAME

import torch
from PIL import Image

root = Path("/opt/ComfyUI")
assert json.loads(Path("/run/rawphone-status.json").read_text())["local_ready"]
assert torch.cuda.is_available()
sample = torch.ones((64,64),device="cuda")
assert (sample @ sample)[0,0].item() == 64
torch.cuda.synchronize()
print(torch.cuda.get_device_name(), torch.version.cuda, torch.cuda.get_arch_list(), flush=True)
# The CPU browser stage records its vetted API prompt for the known RawPhone graph.
fixture = Path("/usr/local/share/runpod/api-smoke.json")
prompt = json.loads(fixture.read_text())
client = str(uuid.uuid4())
token = base64.b64encode((COMFY_USERNAME+":"+os.environ["COMFYUI_PASSWORD"]).encode()).decode()
def request(path,data=None):
    req = Request("http://127.0.0.1:8188"+path,data=data,
                  headers={"Authorization":"Basic "+token,"Content-Type":"application/json"})
    with urlopen(req, timeout=20) as response:
        return json.load(response)
for mode,width,height in [("Native / preview",1024,1280),("Lanczos 2x",2048,2560),("AI 2x",2048,2560)]:
    prefix="rawphone-smoke/"+uuid.uuid4().hex
    prompt["17"]["inputs"]["mode"]=mode
    prompt["19"]["inputs"]["filename_prefix"]=prefix
    result=request("/prompt", json.dumps({"prompt":prompt,"client_id":client}).encode())
    identifier=result["prompt_id"]
    deadline=time.monotonic()+600
    while time.monotonic()<deadline:
        history=request("/history/"+identifier).get(identifier)
        if history:
            assert history["status"]["status_str"]=="success",history["status"]
            break
        time.sleep(2)
    else:
        raise TimeoutError(mode)
    files=list((root/"output").glob(prefix+"*master.png"))
    assert len(files)==1,files
    with Image.open(files[0]) as image:
        assert image.size==(width,height),image.size
    print(mode,files[0].name,hashlib.sha256(files[0].read_bytes()).hexdigest(),flush=True)
