# RawPhone Social v1.3 on RunPod

This source package uses the exact RawPhone_Social.json from the upload. The local RawPhone pack is bundled and byte-identical to the stated GitHub revision. The public Enhancer and rgthree are installed from pinned source archives. Node 4 is the model-only Power LoRA Loader. Node 22 previews the selected upscale output, and node 19 retains the social exports with a larger display area. Generation uses one diffusion model, one encoder and one VAE, with a choice of RealESRGAN 2x, Lanczos 2x or native output. The default is AI 2x. The saved Power LoRA stack is empty and the enhancement routing switch is off.

## Build and deploy

1. Extract the ZIP into the root of a **private** GitHub repository. Include .github, .dockerignore and .gitattributes. Run the validation workflow in Actions.
2. Review rawphone-preflight in the run artifacts. Only a successful evidence run permits an image to build for publication. If the CPU browser gate reports a difference, keep the failed result and inspect the workflow exporter and browser data from a local evidence build before requesting release. Run locally on Linux amd64 with Docker and enough disk using the command below.
3. On a private repository, manually dispatch the same workflow with publish_candidate checked after authorizing GHCR publication. Use the digest shown in the job summary. Give RunPod pull credentials if the GHCR package is private.
4. Enter the settings in RUNPOD_SETTINGS.md. In Connect, click the blue ComfyUI link. With COMFYUI_PUBLIC=1 the editor opens directly. Otherwise sign in as admin with your COMFYUI_PASSWORD, and JupyterLab with its own credential. Refresh model choices after the verification log and open Original. Download outputs before stopping the Pod.

For local CI diagnosis, use a new empty destination each run:

    docker buildx build --platform linux/amd64 --target evidence --build-arg PREFLIGHT_RUN=local --output type=local,dest=outputs/evidence .
    docker buildx build --platform linux/amd64 --load --build-arg PREFLIGHT_RUN=local -t rawphone:local .

The first command exports evidence even for a failed browser test. Browser dump files may contain private workflow values. Keep them local. The checked stage rejects failed or missing gates before the final image can be built.

## Exact selected models

| Node | Location under models/ | Decimal GB | Source |
|---|---|---:|---|
| 1 UNETLoader | diffusion_models/rawgirlKrea2_v20Fp8.safetensors | 12.820 | Civitai version 3338923, file 3286313 first. Commit-pinned HF fallback has the same SHA-256 and byte count. The local filename matches node 1. |
| 2 CLIPLoader | text_encoders/qwen3vl_4b_fp8_scaled.safetensors | 5.242 | Civitai version 3098281, file 2977940 first. Same-digest official Comfy-Org fallback. Select type krea2 and device default. |
| 11 VAELoader | vae/qwen_image_vae.safetensors | 0.254 | Civitai version 2089517, file 1985231 first. Official Comfy-Org and secondary HF fallbacks have the same digest. |
| 14 UpscaleModelLoader | upscale_models/RealESRGAN_x2plus.pth | 0.067 | Official xinntao v0.2.1 asset. SHA-256 computed from the downloaded official bytes. |

The installer prefers Civitai for the RawGirl FP8 checkpoint, Qwen encoder, RealisticSnapshotKrea2V2 and the smartphone slider when CIVITAI_TOKEN is set. Each has a commit-pinned Hugging Face fallback matched to the exact Civitai file ID by byte count and SHA-256. The two LoRAs install by default into models/loras. Anonymous probes of these Civitai URLs returned HTTP 401. With no token, the installer uses the verified fallback directly. If Civitai fails a range probe or a transfer reconnects, the fallback can supply the same bytes at the next unwritten offset. Every final file must pass the locked size and SHA-256 checks before publication.

RawGirlSpicyV4[Restricted].safetensors requires a CIVITAI_TOKEN with access to version 3428356, file 3323804. It is skipped when the token is absent. There is no verified HF fallback for that file. The exact Qwen VAE also uses Civitai first and its public byte-range probe succeeded without a token. RealESRGAN uses its official GitHub release. The private HF character flow uses the separate settings in RUNPOD_SETTINGS.md.

To use installed LoRAs, open group 02, click **+ Add Lora** in node 4, and select the files. Adding the package does not select any of them. Use the strengths in the workflow's guidance note as starting points.

Outputs are under /opt/ComfyUI/output/RawPhone_Fast. The smoke command, after a locally verified deployment, queues the source workflow's checked API prompt in all three upscale modes with the default enhancement switch and LoRAs off:

    /opt/venv/bin/python /usr/local/lib/rawphone/gpu_smoke.py

## Readiness

The Pod starts ComfyUI, token-protected JupyterLab and the installer concurrently. Container logs show each active transfer at five-second intervals, then report flushing, assembly and verification separately. The 50 MB/s file target is divided among the still-active ranges. If an individual range stays below its share over 25 seconds, a fresh connection requests that range from its next unwritten byte. The remaining ranges continue independently. Exact-size and SHA-256 checks still apply, including on alternate sources. Multipart files compute the digest during assembly to save a second full-file disk read. The startup status must report local_ready=True after model installation and discovery. Open both public proxy URLs to verify external access. Image pulls and extraction appear separately in RunPod System logs. A failed installer leaves both services up and retains staged pieces. After correcting a provider or access issue, restart the installer by restarting the container process only if its current filesystem will be retained. A fresh container downloads again.

The December 12 browser-gate repair, its evidence and test scope are recorded in REPAIR_REPORT.md. The CI summary and preflight artifact identify the exact stage and source line if a check fails.

### Image pulls and passwordless ComfyUI

The Lite reference binds the ComfyUI server on port 8188 without authentication. Its white landing page handles the first cross-site navigation. RawPhone retains the landing page and supports the same no-login experience with COMFYUI_PUBLIC=1. Set that only when you intend to grant access to anyone with the port 8188 URL. Keep JUPYTER_PASSWORD for JupyterLab.

The image still ships four separate runtime layers. The project-file payload and release markers are consolidated into fewer filesystem layers. RunPod's host selects pull concurrency and the filesystem snapshotter. A template cannot demand four concurrent downloads or four concurrent extractions. Container download settings control model weights after the host starts the container. Use the published CI layer metrics and RunPod System logs to compare pulls and extraction on comparable hosts.

Upload the updated .github/workflows/build.yml for this release. The job summary reports the compressed amd64 layer count, total and largest blob. Optionally set the GitHub Actions variable RAWPHONE_BASELINE_IMAGE to the previous immutable GHCR reference for this repository. The summary compares shared blob digests and compressed bytes.

If System logs repeatedly show slow GHCR delivery, create a private Docker Hub repository and configure GitHub Actions variable DOCKERHUB_IMAGE as owner/repository with secrets DOCKERHUB_USERNAME and DOCKERHUB_TOKEN. On manual publish, CI copies the exact image digest with skopeo and checks the mirror before printing its immutable reference. Leave these values blank for ordinary GHCR delivery. Registry settings belong in GitHub Actions. Use RunPod registry pull credentials for either private image. Compare the same digest on comparable hosts with cold cache and record layer download and extraction separately. The alternate registry changes the download route. The RunPod host controls extraction and the three-minute target needs a fresh timing check.
