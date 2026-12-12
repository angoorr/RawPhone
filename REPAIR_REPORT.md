# RawPhone CI repair

## Recorded GitHub failure

Run 48951599737, job 150559905849, commit 831aee2a620714d722c4493a7f2df4a9f040cae3. Artifact 16607104111 matched SHA-256 57a2dba6d1b9708e575a364de42ac6ee2fe7253c73a75bc48915ac9d5e3ce9f4. It contained status 1 and result.json reporting AssertionError during editor import/export. The log shows ComfyUI and JupyterLab responding and all four fixture weights discoverable before that assertion. The earlier 502s ended when ComfyUI bound its backend. The Jupyter 403 was the expected anonymous-access test. The shell exit in the screenshot correctly blocked release. The old artifact omitted the browser events and traceback, so the original assertion location cannot be recovered from that artifact.

## Local reproduction and repairs

Replayed frontend 1.61.13 with the identical served bundle hash b6f9a241e34fe407a2b57f549bb5bed41b973f930ed3e61603083835b3385f72, the pinned backend, both RawPhone packs, CPU Torch 2.9.1 and Caddy 2.10.2. This Windows editor fixture used Edge Chromium and a PyAV test stub because Application Control blocked the video DLL. No video execution, GPU inference or Linux build was included.

The old Playwright request interception attached Authorization to regular HTTP requests but bypassed Chromium's normal Basic authentication challenge. The gateway replay with that interception reported errors from the frontend's network module. Removing the interception and letting Chromium authenticate with the configured HTTP credentials gave an actual WebSocket upgrade with status 101 in both fresh browser contexts. The test now requires this upgrade. The gateway still enforces authentication for protected routes.

The direct editor replay independently showed numeric IDs in persisted JSON and string IDs in live graph state. The validator now checks that their identities match. MarkdownNote nodes 3 and 5 reach the pinned editor's minimum height of 88 pixels. Both stay within their original groups and their body rectangles overlap no other nodes. The validated export also emits named widgets, null metadata and reorders the indexed link table. The pinned group canvas draws the global font size and its serializer omits the legacy font_size field. The new contract validates the complete expected representation and derived prompt, including original named and positional values, both link endpoints, and the observed geometry. Unknown additions or changes remain fatal. The original workflow file is byte-identical.

The release gate now reports the failing browser operation, exception class and source line. The artifact includes structured browser events, WebSocket response status and hashed field differences. Browser export is staged before evaluating late browser events. The checked Docker stage still independently validates the result fingerprint and all gate statuses before production.

## Test status

PASS: evidence archive checksum and offline rejection of the actual failed artifact. PASS: raw graph projection against captured real-browser output, followed by authenticated import/export/reopen and compiled-prompt equivalence through the local Caddy fixture. PASS: release-gate and strict graph regression tests. The Linux Buildx release and new GitHub Actions run remain unexecuted on this revision. GPU inference and public RunPod access remain unvalidated.

Sources: [GitHub job](https://github.com/angoorr/RawPhone/actions/runs/48951599737/job/150559905849), [Playwright requests](https://playwright.dev/python/docs/api/class-route), [Playwright browser context authentication](https://playwright.dev/python/docs/api/class-browser#browser-new-context-option-http-credentials), [Caddy reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy), [pinned graph serializer](https://github.com/Comfy-Org/ComfyUI_frontend/blob/v1.61.13/src/utils/executionUtil.ts), [pinned group renderer and serializer](https://github.com/Comfy-Org/ComfyUI_frontend/blob/v1.61.13/src/lib/litegraph/src/LGraphGroup.ts), [pinned Markdown widget](https://github.com/Comfy-Org/ComfyUI_frontend/blob/v1.61.13/src/renderer/extensions/vueNodes/widgets/composables/useMarkdownWidget.ts).
