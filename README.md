# RawPhone Social v1.2 on RunPod

This source package uses the exact RawPhone_Social.json from the upload. The local RawPhone pack is bundled and byte-identical to the stated GitHub revision. The public Enhancer is installed as a separate pinned package. Generation uses one diffusion model, one encoder and one VAE, with a choice of RealESRGAN 2x, Lanczos 2x or native output. The default is AI 2x. LoRA choices are all None and the enhancement routing switch is off.

## Build and deploy

1. Extract the ZIP into the root of a **private** GitHub repository. Include .github, .dockerignore and .gitattributes. Run the validation workflow in Actions.
2. Review rawphone-preflight in the run artifacts. Only a successful evidence run permits an image to build for publication. If the CPU browser gate reports a difference, keep the failed result and inspect the workflow exporter and browser data from a local evidence build before requesting release. Run locally on Linux amd64 with Docker and enough disk using the command below.
3. On a private repository, manually dispatch the same workflow with publish_candidate checked after authorizing GHCR publication. Use the digest shown in the job summary. Give RunPod pull credentials if the GHCR package is private.
4. Enter the settings in RUNPOD_SETTINGS.md. In Connect, click the blue ComfyUI link and sign in as admin with your COMFYUI_PASSWORD, and JupyterLab with its own credential. Refresh model choices after the verification log and open Original. Download outputs before stopping the Pod.

For local CI diagnosis, use a new empty destination each run:

    docker buildx build --platform linux/amd64 --target evidence --build-arg PREFLIGHT_RUN=local --output type=local,dest=outputs/evidence .
    docker buildx build --platform linux/amd64 --load --build-arg PREFLIGHT_RUN=local -t rawphone:local .

The first command exports evidence even for a failed browser test. Browser dump files may contain private workflow values. Keep them local. The checked stage rejects failed or missing gates before the final image can be built.

## Exact selected models

| Node | Location under models/ | Decimal GB | Source |
|---|---|---:|---|
| 1 UNETLoader | diffusion_models/rawgirlKrea2_v20Fp8.safetensors | 12.820 | README-supplied HF mirror. Its LFS SHA-256 matches the supplied release digest. |
| 2 CLIPLoader | text_encoders/qwen3vl_4b_fp8_scaled.safetensors | 5.242 | Official Comfy-Org Krea-2 repository. Select type krea2 and device default. |
| 11 VAELoader | vae/qwen_image_vae.safetensors | 0.254 | Official Comfy-Org Krea-2 repository. Same-digest HF mirror recorded. |
| 14 UpscaleModelLoader | upscale_models/RealESRGAN_x2plus.pth | 0.067 | Official xinntao v0.2.1 asset. SHA-256 computed from the downloaded official bytes. |

The startup manifest installs **RealisticSnapshotKrea2V2.safetensors** and **krea-smartphone-photo-slider.safetensors** into models/loras. Their commit-pinned Hugging Face mirrors matched both the Civitai release SHA-256 and expected byte count, and passed nonzero byte-range probes. To also download **RawGirlSpicyV4[Restricted].safetensors**, bind CIVITAI_TOKEN from an account authorized for the exact file (version 3428356, file 3323804). An anonymous probe returned 401, so its authenticated range remains to be validated on the Pod. The installer lists it as skipped when the token is absent. Select any installed LoRA manually at node 4, whose three saved choices remain None. A private HF character uses the separate settings in RUNPOD_SETTINGS.md.

Outputs are under /opt/ComfyUI/output/RawPhone_Fast. The smoke command, after a locally verified deployment, queues the source workflow's checked API prompt in all three upscale modes with the default enhancement switch and LoRAs off:

    /opt/venv/bin/python /usr/local/lib/rawphone/gpu_smoke.py

## Readiness

The pod starts authenticated ComfyUI and JupyterLab alongside the installer. Container logs show per-file five-second transfer speeds and recovered offsets. The startup status must report local_ready=True after model installation and discovery. Open both public proxy URLs to verify external access. Image pulls and extraction appear separately in RunPod System logs. A failed installer leaves both services up and retains staged pieces. After correcting a provider or access issue, restart the installer by restarting the container process only if its current filesystem will be retained. A fresh container downloads again.

The December 12 browser-gate repair, its evidence and test scope are recorded in REPAIR_REPORT.md. The CI summary and preflight artifact identify the exact stage and source line if a check fails.
