# RunPod settings

| Setting | Value |
|---|---|
| Pod type | GPU Pod in Secure Cloud |
| GPU | 1× RTX 4090, 24 GB VRAM. Select a host supporting CUDA 13.0, with NVIDIA 580-family or newer driver and at least 32 GB host RAM. This target is unbenchmarked. |
| Image | After successful private GHCR publication, copy the exact ghcr.io/OWNER/rawphone-social@sha256:… from CI. Use RunPod registry authentication for a private image. |
| Start command / entrypoint override | Blank |
| Container disk | 70 GB |
| Volume disk / network volume | 0 GB / none |
| HTTP services | 8188 ComfyUI and 8888 JupyterLab |
| TCP, UDP, SSH | Blank or off for this deployment |

| Environment key | Value |
|---|---|
| JUPYTER_PASSWORD | Required. Bind a unique RunPod secret. Startup passes its value as the Jupyter token and uses it for Connect-style status checks. |
| COMFYUI_PASSWORD | Required. Bind a separate unique secret. Use a 32–64 character URL-safe value with username comfy. |
| HF_TOKEN | Leave blank for the public defaults. Bind a private-repository read secret when enabling a private HF character. |
| CIVITAI_TOKEN | Leave blank. The four default sources use public Hugging Face and GitHub URLs. |
| CHARACTER_LORA_URL | Leave blank to skip. For a private HF character enter its plain direct https://huggingface.co/OWNER/REPO/resolve/main/NAME.safetensors URL. |
| CHARACTER_LORA_FILENAME | Optional explicit .safetensors basename. Usually blank. |
| CHARACTER_LORA_SHA256 | Optional trusted digest for HF. Required for a non-HF character source. Usually blank. |
| MODEL_DOWNLOAD_WORKERS | Blank means one job per enabled file, four by default or five with a character. An override is 1–32. |
| MODEL_STREAMS_PER_LARGE_FILE | Blank for automatic tiers. Integer 1–4 acts as a cap. The checkpoint uses four connections and the encoder three. A 457 MB character uses two. |
| MODEL_MAX_CONNECTIONS | Blank means 32. Override 1–64. |
| MODEL_MAX_CONNECTIONS_PER_ORIGIN | Blank means up to eight, bounded by the global cap. |
| MODEL_TRANSFER_TIMEOUT | Blank means 3600 seconds. Override 1–86400. This recovery deadline differs from the ten-minute cold-start target. |

The manifest totals 18.384 GB. The downloader can temporarily hold multipart staging plus assembled candidates up to another 18.063 GB. Estimate 12 GB for the expanded runtime and 8 GB for outputs/cache. That is about 56.45 GB before reserve, or 57.36 GB with a 457 MB character staged in two pieces. A 70 GB disk gives approximately 12.6 GB headroom in that case.

Illustrative ten-minute budget is 150 s scheduling, pull and extraction, 405 s overlapping transfers and startup, and 45 s remaining verification and browser access. The fixed weights need approximately 45.4 MB/s aggregate during the transfer window. A 457 MB character moves that to 46.5 MB/s. At a sustained 100 MB/s the model bytes alone take about 184 seconds. Host pull time, throughput and actual Pod readiness remain to be measured.
