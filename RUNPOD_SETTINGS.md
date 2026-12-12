# RunPod settings

| Setting | Value |
|---|---|
| Pod type | GPU Pod in Secure Cloud |
| GPU | 1× RTX 4090, 24 GB VRAM. Select a host supporting CUDA 13.0, with NVIDIA 580-family or newer driver and at least 32 GB host RAM. This target is unbenchmarked. |
| Image | After successful publication, use the immutable GHCR digest or the verified optional Docker Hub mirror from the GitHub Actions summary. Use RunPod registry authentication for the chosen private image. |
| Start command / entrypoint override | Blank |
| Container disk | 70 GB |
| Volume disk / network volume | 0 GB / none |
| HTTP services | 8188 ComfyUI and 8888 JupyterLab |
| TCP, UDP, SSH | Blank or off for this deployment |

| Environment key | Value |
|---|---|
| JUPYTER_PASSWORD | Required. Bind a unique RunPod secret. Startup passes its value as the Jupyter token and uses it for Connect-style status checks. |
| COMFYUI_PUBLIC | Optional. Set to `1` to open ComfyUI from the blue link without a login. Anyone with the port 8188 proxy URL can access the editor and API in this mode. Omit to require sign-in. |
| COMFYUI_PASSWORD | Required when COMFYUI_PUBLIC is unset or 0. Bind a separate unique secret. Use a 32–64 character URL-safe value with username admin. The old comfy username is also accepted. Click the blue ComfyUI link before the browser asks for credentials. |
| HF_TOKEN | Leave blank for the public defaults. Bind a private-repository read secret when enabling a private HF character. |
| CIVITAI_TOKEN | Bind a RunPod secret to try Civitai first for the checkpoint, Qwen encoder, Snapshot V2 and the smartphone slider. These use verified public HF fallbacks when the secret is unset or the Civitai source is unavailable. The restricted RawGirl Spicy LoRA requires access to version 3428356, file 3323804 and is skipped if the secret is unset. The Qwen VAE Civitai endpoint accepted an anonymous range request. |
| CHARACTER_LORA_URL | Leave blank to skip. For a private HF character enter its plain direct https://huggingface.co/OWNER/REPO/resolve/main/NAME.safetensors URL. |
| CHARACTER_LORA_FILENAME | Optional explicit .safetensors basename. Usually blank. |
| CHARACTER_LORA_SHA256 | Optional trusted digest for HF. Required for a non-HF character source. Usually blank. |
| MODEL_DOWNLOAD_WORKERS | Blank means one job per enabled file, six by default, seven if you enable either the restricted LoRA or a character, and eight if both are enabled. An override is 1–32. |
| MODEL_STREAMS_PER_LARGE_FILE | Blank for automatic tiers. Integer 1–4 acts as a cap with a two-piece minimum above 400 MB. The checkpoint uses four connections, and the encoder and VAE use three. A 457 MB character uses two. |
| MODEL_MAX_CONNECTIONS | Blank means 32. Override 1–64. |
| MODEL_MAX_CONNECTIONS_PER_ORIGIN | Blank means up to eight, bounded by the global cap. |
| MODEL_TRANSFER_TIMEOUT | Blank means 3600 seconds. Override 1–86400. This recovery deadline differs from the ten-minute cold-start target. |

The six default weights total about 19.97 GB. Parallel piece assembly can temporarily add about 19.63 GB. With an estimated 12 GB for the expanded runtime and 8 GB for outputs/cache, budget about 59.60 GB before reserve. Add 0.23 GB for the restricted LoRA and 0.91 GB of peak storage for a 457 MB character. A 70 GB disk leaves about 9.3 GB of headroom with both enabled.

With a 405-second model transfer window, six default files need about 49.3 MB/s aggregate. Host image pull, asset throughput and actual readiness vary by Pod. Port 8188 opens a static white landing page with a blue ComfyUI link. In public mode the link opens the editor directly. With authentication enabled, sign in after clicking. JupyterLab always requires its own token. Civitai and HF tokens belong in RunPod Secrets, separate from the ComfyUI password.
