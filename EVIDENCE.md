# Build evidence

| Area | Status | Evidence |
|---|---|---|
| Immutable source and graph | PASS | SHA-256 7b3d23481fc5985969d1f724e5c9f4ec32c910a31f4df8bdd5ff773bcb4bfbbf. 21 nodes, 19 reciprocal links, acyclic, four exact loader selections. |
| Local RawPhone pack | PASS, static | SHA-256 matches file at repository commit 27beb26e12bebba895e9b1a2e28811899b12ee37. Bundles four registered classes. |
| Public Enhancer 1.4.2 | PASS, static | Archive SHA-256 is in manifest/packs.json. At bcf96696fd8c662df5548d796a300f28d5511fc2, advanced.py registers Krea2T-Enhancer-Advanced with MODEL, enabled, strength, text_scale, debug. Imports use torch, transformers and ComfyUI. |
| Required asset provenance and transfer pre-probe | PASS | Every primary URL returned exact HTTP 206 for bytes 1-1 and the published file length. HF file metadata provides SHA-256 and pinned commit. Downloaded and hashed the complete official RealESRGAN file. Full 18.384 GB install remains NOT_RUN. |
| Range fixtures | PASS | 16 local fixture tests for stalls, retained offsets, multipart, integrity, alternate source, private HF identity and rejected private-network URLs. Files tested using local fixture bytes only. |
| Linux dependency resolution | NOT_RUN | Pins in Dockerfile cover base images, ComfyUI and frontend, torch family, Jupyter and pinned node source. OS and transitive Python wheel hashes are not fully locked. Docker and native CUDA were unavailable locally. |
| Auth, Docker image and browser V02–V08 | NOT_RUN | Container checks and fail-closed evidence stage are included. Live serializer migration rules, geometry and public proxy behavior need verification against the candidate. |
| Registry, actual GPU inference, public browser and cold start | NOT_RUN | The settings sheet gives an estimate only. The image remains unpublished. |

Prior Studio-specific CRT, rgthree, ONNX, OpenCV and Albumentations incidents do not identify dependencies in this graph. No historical frontend patch is pre-applied. Browser initialization, export, immutable evidence, partial-download behavior, auth and Pod release checks remain applicable. No third-party style was substituted and no custom precision was selected.

## Deployed log and follow-up

The reported six-minute Pod installed all four previously configured assets and reported local readiness at process +41.2 seconds. The manifest had no style LoRAs, and the character download was disabled. This update adds two public digest-verified style downloads plus the official restricted Civitai file when a token is provided. It also adds the reference-style link and startup milestone logs. The observed browser username was admin while the old gateway configured only comfy. The revised gateway protects the editor, API and WebSocket and accepts both names.
