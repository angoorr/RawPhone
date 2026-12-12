import hashlib
import json
from pathlib import Path
from collections import Counter, defaultdict, deque

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:
            raise ValueError(f"Duplicate JSON key {k}")
        out[k]=v
    return out

def invalid(value):
    raise ValueError(f"Nonfinite number {value}")

root=Path(__file__).resolve().parents[1]
def parse(p):
    return json.loads((root/p).read_bytes(),object_pairs_hook=unique,parse_constant=invalid)
audit=parse("manifest/graph-audit.json")
graph=parse("workflows/Original.json")
assert hashlib.sha256((root/"workflows/Original.json").read_bytes()).hexdigest()==audit["sha256"]
nodes={x["id"]:x for x in graph["nodes"]}
assert len(nodes)==22 and len(nodes)==len(graph["nodes"])
assert {(n["id"],n["type"]) for n in parse("manifest/nodes.json")}=={(i,n["type"]) for i,n in nodes.items()}
seen=set()
edges=defaultdict(list)
incoming=Counter()
for i,a,out,b,inp,typ in graph["links"]:
    assert i not in seen
    seen.add(i)
    output=nodes[a]["outputs"][out]
    port=nodes[b]["inputs"][inp]
    assert i in output["links"] and i==port["link"] and output["type"]==typ and port["type"]==typ
    edges[a].append(b)
    incoming[b]+=1
queue=deque(i for i in nodes if incoming[i]==0)
visited=0
while queue:
    visited+=1
    for b in edges[queue.popleft()]:
        incoming[b]-=1
        if not incoming[b]:
            queue.append(b)
assert len(seen)==20 and visited==len(nodes)
assets=parse("manifest/assets.lock.json")
assert len(assets)==len({a["destination"] for a in assets})==7
for a in assets:
    p=Path(a["destination"])
    assert not p.is_absolute() and ".." not in p.parts and len(a["sha256"])==64
    if a["required"]:
        assert nodes[a["nodes"][0]]["widgets_values"][0]==p.name
    else:
        assert a["nodes"]==[4] and p.parts[0]=="loras"
        assert nodes[4]["type"]=="Power Lora Loader (rgthree)"
        assert nodes[4]["widgets_values"]==[{}, {"type":"PowerLoraLoaderHeaderWidget"}, {}, ""]
        assert a["requires_token"]=="CIVITAI_TOKEN" if "requires_token" in a else a["install_by_default"]
    if "civitai_file_id" in a:
        version = a["identity_source"].rsplit("/", 1)[-1]
        expected_url = f"https://civitai.red/api/download/models/{version}?fileId={a['civitai_file_id']}"
        assert a["urls"][0] == expected_url
        if "requires_token" not in a:
            assert len(a["urls"]) >= 2
            assert all(url.startswith("https://huggingface.co/") for url in a["urls"][1:])
            if "primary_token" in a:
                assert a["primary_token"] == "CIVITAI_TOKEN"
pack=parse("manifest/packs.json")
p=root/"custom_nodes/ComfyUI-RawPhone-Fast/__init__.py"
assert hashlib.sha256(p.read_bytes()).hexdigest()==pack["local_node_sha256"]
assert "workflows/Original.json -text" in (root/".gitattributes").read_text()
print("Verified immutable workflow, 22 node identities, 20 reciprocal graph links, dependency roles and 4 exact load selections and 3 optional LoRA assets.")
