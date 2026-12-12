# syntax=docker/dockerfile:1.7
FROM scratch AS project-files
COPY custom_nodes/ /opt/ComfyUI/custom_nodes/
COPY workflows/Original.json /opt/ComfyUI/user/default/workflows/Original.json
COPY manifest/ /usr/local/share/runpod/
COPY scripts/ /usr/local/lib/rawphone/
COPY scripts/jupyter_entry.py /opt/jupyter/lib/python3.12/site-packages/jupyter_entry.py

FROM caddy:2.10.2-alpine@sha256:d8c17a862962def15cde69863a3a463f25a2664942eafd7bdbf050e9c3116b83 AS gateway
FROM nvidia/cuda:13.0.3-base-ubuntu24.04@sha256:97d085a7423ee18ec483a2878b9be2c976dc4ba908aef96518beb00e1899dcc4 AS system
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PATH=/opt/venv/bin:$PATH COMFYUI_ROOT=/opt/ComfyUI
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git python3 python3-venv python3-dev gcc g++ libgomp1 libgl1 libglib2.0-0 libsndfile1 && rm -rf /var/lib/apt/lists/*
FROM system AS wheels
RUN --mount=type=bind,source=scripts/split_runtime.py,target=/tmp/split_runtime.py \
    python3 -m venv /opt/venv && pip install --no-compile --index-url https://download.pytorch.org/whl/cu130 'torch==2.9.1' 'torchvision==0.24.1' 'torchaudio==2.9.1' \
    && cd /opt/venv && find . -type f -print0 | sort -z | xargs -0 sha256sum > /runtime.SHA256 \
    && find . -printf '%P|%y|%m|%l\n' | sort > /runtime.layout && /usr/bin/python3 /tmp/split_runtime.py
FROM system AS runtime
COPY --from=wheels /opt/venv/ /opt/venv/
COPY --from=wheels /runtime-parts/0/ /opt/venv/
COPY --from=wheels /runtime-parts/1/ /opt/venv/
COPY --from=wheels /runtime-parts/2/ /opt/venv/
RUN --mount=type=bind,from=wheels,source=/runtime.SHA256,target=/tmp/runtime.SHA256 \
    --mount=type=bind,from=wheels,source=/runtime.layout,target=/tmp/runtime.layout \
    cd /opt/venv && find . -printf '%P|%y|%m|%l\n' | sort | diff - /tmp/runtime.layout && sha256sum --quiet -c /tmp/runtime.SHA256
WORKDIR /opt/ComfyUI
RUN git init -q && git fetch --depth=1 https://github.com/Comfy-Org/ComfyUI.git 914894e84ba3cf23011d29307f9b5b9c28f9768b \
    && git checkout --detach FETCH_HEAD && rm -rf .git \
    && printf 'torch==2.9.1\ntorchvision==0.24.1\ntorchaudio==2.9.1\n' >/tmp/cuda-constraints \
    && pip install --no-compile -c /tmp/cuda-constraints -r requirements.txt && pip check \
    && python -c 'import torch, torchvision, spandrel, transformers, PIL, safetensors; assert torch.version.cuda == "13.0"'
RUN mkdir -p custom_nodes/rgthree-comfy \
    && curl -fsSL https://codeload.github.com/rgthree/rgthree-comfy/tar.gz/bc48c6aaeca87bedbc14245d89f9bc6be37a630e -o /tmp/rgthree.tgz \
    && echo '13099cde4d2b1da0cdcec1d3aae934dcc7dde23f71e496795882311ff48ac0bd  /tmp/rgthree.tgz' | sha256sum -c - \
    && tar -xzf /tmp/rgthree.tgz --strip-components=1 -C custom_nodes/rgthree-comfy && rm /tmp/rgthree.tgz \
    && pip install --no-compile -c /tmp/cuda-constraints -r custom_nodes/rgthree-comfy/requirements.txt && pip check \
    && mkdir -p custom_nodes/ComfyUI-Krea2-Enhancer \
    && curl -fsSL https://codeload.github.com/perfectgf/ComfyUI-Krea2-Enhancer/tar.gz/bcf96696fd8c662df5548d796a300f28d5511fc2 -o /tmp/enhancer.tgz \
    && echo '72c927dacc4bfa5559ffe1c0ea7df28f7cea267c3ce9a7b26cab38682bf98d40  /tmp/enhancer.tgz' | sha256sum -c - \
    && tar -xzf /tmp/enhancer.tgz --strip-components=1 -C custom_nodes/ComfyUI-Krea2-Enhancer && rm /tmp/enhancer.tgz
RUN python3 -m venv /opt/jupyter && /opt/jupyter/bin/pip install --no-compile jupyterlab==4.6.5 jupyter-server==2.21.1 && /opt/jupyter/bin/pip check
COPY --from=gateway /usr/bin/caddy /usr/local/bin/caddy
COPY --from=project-files / /
EXPOSE 8188 8888
ENTRYPOINT ["/opt/venv/bin/python","/usr/local/lib/rawphone/start_services.py"]
FROM runtime AS browser
RUN pip install playwright==1.56.0 && playwright install --with-deps chromium
ARG PREFLIGHT_RUN=local
RUN mkdir /evidence && python /usr/local/lib/rawphone/preflight.py /evidence "$PREFLIGHT_RUN"
FROM scratch AS evidence
COPY --from=browser /evidence/ /
FROM browser AS checked
RUN python /usr/local/lib/rawphone/require_preflight.py /evidence "$PREFLIGHT_RUN" \
    && mkdir /release \
    && cp /evidence/result.json /release/preflight-result.json \
    && cp /evidence/api-smoke.json /release/api-smoke.json
FROM runtime AS production
COPY --from=checked /release/ /usr/local/share/runpod/
