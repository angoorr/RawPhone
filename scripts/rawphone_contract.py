"""RawPhone's independently derived editor and prompt contracts for frontend 1.61.13."""
from copy import deepcopy

from workflow_export import expected_export, raw_differences

BUNDLE_SHA256 = "b6f9a241e34fe407a2b57f549bb5bed41b973f930ed3e61603083835b3385f72"

POWER_LORA = "Power Lora Loader (rgthree)"
DIVIDERS = ("divider", "divider#2")

WIDGET_NAMES = {
    "UNETLoader": ("unet_name", "weight_dtype"),
    "CLIPLoader": ("clip_name", "type", "device"),
    "MarkdownNote": ("text",),
    POWER_LORA: ("divider", "PowerLoraLoaderHeaderWidget", "divider#2", "➕ Add Lora"),
    "CLIPTextEncode": ("text",),
    "EmptyLatentImage": ("width", "height", "batch_size"),
    "KSampler": ("seed", "control_after_generate", "steps", "cfg", "sampler_name", "scheduler", "denoise"),
    "VAELoader": ("vae_name",),
    "UpscaleModelLoader": ("model_name",),
    "ImageScaleBy": ("upscale_method", "scale_by"),
    "RawPhoneUpscaleChoice": ("mode",),
    "RawPhoneSocialExport": ("filename_prefix", "export_mode", "save_master", "jpeg_quality", "crop_x", "crop_y"),
    "Krea2T-Enhancer-Advanced": ("enabled", "strength", "text_scale", "debug"),
    "RawPhoneEnhancerChoice": ("enabled",),
}
SOCKET_DEFAULTS = ("color_off","color_on","dir","label","locked","nameLocked","pos","removable","shape")


def widget_values(node):
    values = node.get("widgets_values", [])
    names = WIDGET_NAMES.get(node["type"], ())
    if len(names) != len(values):
        raise ValueError(f"Unexpected source widget count at node {node['id']}")
    return dict(zip(names,values))


def expected_representation(original):
    expected = expected_export(original)
    # The graph model's V0.4 serializer emits these absent values as JSON null.
    expected.update(definitions=None, floatingLinks=None)
    expected["extra"].update(reroutes=None, frontendVersion="1.61.13")
    for group in expected["groups"]:
        # This pinned canvas renders GROUP_TEXT_SIZE regardless of the legacy group field.
        if group.pop("font_size") != 22:
            raise ValueError("Unexpected RawPhone source group font setting")
    for node in expected["nodes"]:
        node.setdefault("showAdvanced",None)
        # PreviewImage renders a synthetic empty output socket for its inline preview.
        if node["type"] == "PreviewImage" and node["outputs"] == []:
            node["outputs"].append({"name": "images", "type": "IMAGE", "links": None})
        for slot in node["inputs"]+node["outputs"]:
            for key in SOCKET_DEFAULTS:
                slot.setdefault(key,None)
        for slot in node["outputs"]:
            slot.setdefault("slot_index",None)
        named = widget_values(node)
        if named:
            node["widgets_values_named"]=named
        else:
            node.pop("widgets_values",None)
        # The pinned Markdown renderer grows the VAE note to its widget minimum.
        if node["id"] == 13:
            if node["type"] != "MarkdownNote" or node["size"] != [618, 76]:
                raise ValueError("Markdown size rule does not match the shipped nodes")
            node["size"][1]=88
    return expected


def normalize_links(doc):
    copy=deepcopy(doc)
    # Link storage order is independent of explicitly identified endpoints and positional ports.
    ids=[row[0] for row in copy["links"]]
    if len(ids)!=len(set(ids)):
        raise AssertionError("Duplicate link ID")
    copy["links"].sort(key=lambda row:row[0])
    return copy


def representation_differences(source, actual):
    return raw_differences(normalize_links(expected_representation(source)),normalize_links(actual))


def expected_prompt(source):
    nodes={n["id"]:n for n in source["nodes"]}
    prompt={}
    for i,n in nodes.items():
        if n["type"]=="MarkdownNote":
            continue
        inputs=widget_values(n)
        inputs.pop("control_after_generate",None)
        if n["type"] == POWER_LORA:
            for name in DIVIDERS:
                inputs.pop(name)
        prompt[str(i)]={"class_type":n["type"],"inputs":inputs}
    for _,origin,out,target,inp,_ in source["links"]:
        key=nodes[target]["inputs"][inp]["name"]
        prompt[str(target)]["inputs"][key]=[str(origin),out]
    return prompt


def check_prompt(source, result):
    observed={str(i):{k:n[k] for k in ("class_type","inputs")} for i,n in result.items()}
    differences=raw_differences(expected_prompt(source),observed)
    if differences:
        raise AssertionError(f"Unexpected compiled prompt difference at {differences[0]['path']}")


def check_presentation(source, actual):
    target=expected_representation(source)
    expected={str(n["id"]):n for n in target["nodes"]}
    observed={str(n["id"]):n for n in actual}
    if len(actual)!=len(observed) or expected.keys()!=observed.keys():
        raise AssertionError("Live graph identities differ from the workflow")
    for i,n in expected.items():
        for key in ("title","pos","size"):
            if observed[i][key]!=n[key]:
                raise AssertionError(f"Unexpected live {key} at node {i}")
    for i in ("13",):
        x,y=observed[i]["pos"]
        w,h=observed[i]["size"]
        if not any(gx<=x and gy<=y and x+w<=gx+gw and y+h<=gy+gh
                   for gx,gy,gw,gh in (g["bounding"] for g in target["groups"])):
            raise AssertionError(f"Note {i} moved outside its group")
        for j,node in observed.items():
            if i==j:
                continue
            nx,ny=node["pos"]
            nw,nh=node["size"]
            if max(x,nx)<min(x+w,nx+nw) and max(y,ny)<min(y+h,ny+nh):
                raise AssertionError(f"Note {i} intersects node {j}")
