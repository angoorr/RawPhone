# RawPhone v1.3 validation evidence

- Workflow SHA-256 is 8e64431c403b06f986f18933f379cd27ae32f3e87daf74cabafc2c106d38141e. It has 22 nodes, 20 reciprocal links, and four unchanged required model selections. The Power LoRA stack is empty and the new PreviewImage consumes the selected upscale route.
- The bundled RawPhone file is byte-identical to the uploaded node and the existing GitHub pin at 27beb26e12bebba895e9b1a2e28811899b12ee37. The rgthree archive is locked by Git revision and SHA-256 in manifest/packs.json. Its pinned requirements file is empty. The enhancer and ComfyUI pins carry forward.
- The Civitai version API confirms all six exact file IDs and locked SHA-256 values. The checkpoint, encoder, Snapshot V2, smartphone slider and restricted LoRA returned HTTP 401 without a token. The Civitai VAE returned HTTP 206 for bytes 0–0 and 1–1 with the expected total. The six pinned HF URLs reported matching SHA-256 and file sizes and each served byte 1 by HTTP 206.
- The official RealESRGAN release is unchanged. Its locked SHA-256 was computed from the complete upstream file in the previous revision.
- Source archive checks and local fixtures cover model discovery, the Civitai preference and fallback policy, stalls, retained offsets, multipart assembly and final hash validation. The pinned editor is tested with the actual custom nodes and placeholder weight files to cover workflow import, tab activation, export, reopen and WebSocket connectivity. The projected browser export accounts for the empty rgthree widget shell, the preview's synthetic output slot and the renderer's minimum VAE-note height. The shipped workflow is never rewritten.
- Credentialed Civitai delivery, Linux image publication, GPU inference and fresh RunPod deployment timing require external verification.

## Model installer timing follow-up

In logs (36), all seven enabled files started within about 1.4 seconds. The checkpoint and encoder reached their full byte counts at about 114 seconds after container startup. Their 0.0 MB/s lines came from the old reporter while finalization was pending. The log ended before final verification. This revision uses the user's 50 MB/s per-file recovery target in place of the reference 2 MB/s per-piece floor, and prints disk finalization separately. It hashes assembled pieces in the same pass that joins them. The layer path retains the reference balanced four-way runtime partition and gzip settings. The optional mirror and baseline comparison require a publishing run. Live transfer/finalization and image pull timings remain unmeasured for this revision.

REPAIR_REPORT.md documents the earlier v1.2 CI failure and repair.
