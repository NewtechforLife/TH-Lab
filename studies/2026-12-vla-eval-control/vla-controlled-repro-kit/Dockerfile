# syntax=docker/dockerfile:1.6
# =============================================================================
# VLA 통제 재현 실험 이미지
# -----------------------------------------------------------------------------
# 이미지가 나뉘는 이유는 하나다: MuJoCo 버전이 "통제 요인"이라서 한 컨테이너 안에서
# 두 버전을 섞을 수 없다. 그래서 MUJOCO_VERSION 은 빌드 인자이고, 같은 버전의 셀만
# 한 이미지에서 돈다. src/eval_libero_controlled.py 가 런타임에 mujoco.__version__ 을
# 확인해 다르면 즉시 실패한다.
#
# 타깃
#   analysis       : numpy/scipy/pyyaml 만. GPU·시뮬레이터 없이 분석/테스트.
#   openpi-server  : openpi(JAX) 정책 서버. 시뮬레이터 없음. GPU 필요.
#   openpi         : LIBERO 시뮬레이터 + openpi_client. 서버에 websocket 으로 붙는다.
#   oft            : LIBERO + OpenVLA-OFT 공식 의존성(transformers fork, tensorflow).
#   smolvla        : LIBERO + LeRobot(smolvla, libero extras).
#
# 설치 명령은 모두 각 저장소의 공식 문서를 따른다(주석의 URL).
# 마지막 단계에서 항상 `pip install mujoco==${MUJOCO_VERSION}` 을 다시 실행해
# 스택이 끌어온 MuJoCo 를 통제값으로 덮어쓴다.
# =============================================================================

ARG CUDA_BASE=nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04

# ----------------------------------------------------------------------------- os
FROM ${CUDA_BASE} AS os-base

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MUJOCO_GL=egl \
    PYOPENGL_PLATFORM=egl \
    NVIDIA_VISIBLE_DEVICES=all \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics

# libegl1/libgl1/libglvnd0/libopengl0: headless EGL rendering for MuJoCo (MUJOCO_GL=egl).
# libglew/libosmesa: fallbacks if the driver exposes no EGL device.
# ffmpeg/libav*: episode replay and LeRobot video decoding.
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3.10 python3.10-venv python3-pip python3-dev \
        git git-lfs curl wget ca-certificates \
        build-essential pkg-config ninja-build \
        libegl1 libgl1 libglvnd0 libglx0 libopengl0 libglew2.2 libosmesa6 \
        libglib2.0-0 libsm6 libxext6 libxrender1 \
        ffmpeg libavcodec-dev libavformat-dev libswscale-dev \
        rsync unzip zstd \
    && rm -rf /var/lib/apt/lists/*

RUN ln -sf /usr/bin/python3.10 /usr/local/bin/python

RUN python -m pip install --upgrade pip setuptools wheel

WORKDIR /kit

# ----------------------------------------------------------------------------- analysis (CPU only)
FROM os-base AS analysis

RUN python -m pip install "numpy==1.26.4" "scipy==1.11.4" "pyyaml==6.0.1" "pytest==8.2.2" "pillow==10.3.0"

COPY src/ /kit/src/
COPY tests/ /kit/tests/
COPY schema/ /kit/schema/
COPY configs/ /kit/configs/
# scripts/ 는 CPU 에서 도는 점검·패키징 도구다(check_env.py, make_package.py).
# README 가 권하는 첫 점검 `docker compose run --rm analysis python scripts/check_env.py`
# 가 이 타깃에서도 돌도록 같이 복사한다.
COPY scripts/ /kit/scripts/
COPY README.md /kit/README.md

ENV PYTHONPATH=/kit/src
CMD ["python", "-m", "pytest", "-q", "tests"]

# ----------------------------------------------------------------------------- simulation base
FROM os-base AS sim-base

# LIBERO 는 이 커밋으로 고정한다(2026-12-15 master HEAD).
ARG LIBERO_COMMIT=8f1084e3132a39270c3a13ebe37270a43ece2a01
# 스택이 요구하는 값. 통제 요인은 아래 MUJOCO_VERSION 하나뿐이다.
ARG ROBOSUITE_VERSION=1.4.1
ARG TORCH_VERSION=2.2.0
ARG MUJOCO_VERSION=3.2.6

# LIBERO 자체 requirements.txt 의 핀(공식): numpy 1.22.4, gym 0.25.2, bddl 1.0.1,
# easydict 1.9, cloudpickle 2.1.0, future 0.18.2, matplotlib 3.5.3,
# hydra-core 1.2.0, einops 0.4.1, opencv-python 4.6.0.66, robomimic 0.2.0.
# numpy 만 1.26.4 로 올렸다(mujoco>=3.2 wheel 과 robosuite 1.4.1 호환). 편차는 README 에 적었다.
RUN python -m pip install "numpy==1.26.4" \
        "torch==${TORCH_VERSION}" \
        "opencv-python==4.6.0.66" \
        "gym==0.25.2" \
        "bddl==1.0.1" \
        "easydict==1.9" \
        "cloudpickle==2.1.0" \
        "future==0.18.2" \
        "matplotlib==3.5.3" \
        "hydra-core==1.2.0" \
        "einops==0.4.1" \
        "robomimic==0.2.0" \
        "thop==0.1.1-2209072238" \
        "termcolor" \
        "imageio==2.34.1" "imageio-ffmpeg==0.4.9" \
        "pillow==10.3.0" "pyyaml==6.0.1" "tqdm" "tyro==0.8.5" \
        "robosuite==${ROBOSUITE_VERSION}"

# LIBERO: https://github.com/Lifelong-Robot-Learning/LIBERO (README: pip install -e .)
RUN git clone https://github.com/Lifelong-Robot-Learning/LIBERO.git /opt/LIBERO && \
    cd /opt/LIBERO && git checkout ${LIBERO_COMMIT} && \
    python -m pip install -e /opt/LIBERO --no-deps

ENV PYTHONPATH=/opt/LIBERO:${PYTHONPATH}

# 통제 요인: 항상 마지막에 설치해 스택이 끌어온 버전을 덮어쓴다.
RUN python -m pip install --no-deps "mujoco==${MUJOCO_VERSION}" && \
    python -c "import mujoco; print('mujoco', mujoco.__version__)"

COPY src/ /kit/src/
COPY schema/ /kit/schema/
COPY configs/ /kit/configs/
COPY scripts/ /kit/scripts/
COPY README.md /kit/README.md

ENV PYTHONPATH=/kit/src:/opt/LIBERO

# ----------------------------------------------------------------------------- openpi (LIBERO client side)
# 공식: examples/libero/README.md — 클라이언트는 openpi_client 패키지만 필요하다.
# (정책은 GPU 서버에서 돌고, 여기서는 websocket 으로 관찰값을 보낸다.)
FROM sim-base AS openpi

ARG OPENPI_REF=main

RUN git clone --depth 1 --branch ${OPENPI_REF} https://github.com/Physical-Intelligence/openpi.git /opt/openpi && \
    python -m pip install -e /opt/openpi/packages/openpi-client && \
    python -c "import openpi_client, mujoco; print('openpi_client ok, mujoco', mujoco.__version__)"

ENV OPENPI_CLIENT_ROOT=/opt/openpi
CMD ["python", "src/eval_libero_controlled.py", "--model", "pi05_libero"]

# ----------------------------------------------------------------------------- OpenVLA-OFT
# 공식: SETUP.md (pip install -e .) + LIBERO.md (experiments/robot/libero/libero_requirements.txt)
# 주의: pyproject 가 transformers fork(moojink/transformers-openvla-oft)와 tensorflow 2.15.0 을
#       요구한다. 그래서 이 타깃만 tensorflow 를 포함한다.
FROM sim-base AS oft

ARG OPENVLA_OFT_REF=main

RUN git clone --depth 1 --branch ${OPENVLA_OFT_REF} https://github.com/moojink/openvla-oft.git /opt/openvla-oft && \
    cd /opt/openvla-oft && \
    python -m pip install -e /opt/openvla-oft && \
    python -m pip install -r /opt/openvla-oft/experiments/robot/libero/libero_requirements.txt && \
    python -m pip install --no-deps "numpy==1.26.4" "robosuite==1.4.1" "mujoco==${MUJOCO_VERSION}" && \
    python -c "import tensorflow as tf, torch, mujoco, robosuite; print('oft stack ok', tf.__version__, torch.__version__, mujoco.__version__)"

ENV OPENVLA_OFT_ROOT=/opt/openvla-oft
ENV HF_HOME=/cache/huggingface
CMD ["python", "src/eval_libero_controlled.py", "--model", "openvla_oft_libero_spatial"]

# ----------------------------------------------------------------------------- SmolVLA (LeRobot)
# 공식: https://github.com/huggingface/lerobot docs/source/libero.mdx + docs/source/smolvla.mdx
#   pip install -e ".[libero]" / ".[smolvla]"
FROM sim-base AS smolvla

ARG LEROBOT_REF=main

RUN git clone --depth 1 --branch ${LEROBOT_REF} https://github.com/huggingface/lerobot.git /opt/lerobot && \
    cd /opt/lerobot && \
    python -m pip install -e "/opt/lerobot[libero,smolvla]" && \
    python -m pip install --no-deps "numpy==1.26.4" "robosuite==1.4.1" "mujoco==${MUJOCO_VERSION}" && \
    python -c "import mujoco, robosuite, lerobot; print('smolvla stack ok', mujoco.__version__)"

ENV HF_HOME=/cache/huggingface
CMD ["python", "src/eval_libero_controlled.py", "--model", "smolvla_libero"]

# ----------------------------------------------------------------------------- openpi policy server (JAX)
# 공식: README.md Installation (uv sync, GIT_LFS_SKIP_SMUDGE=1) + examples/libero/README.md
#   uv run scripts/serve_policy.py --env LIBERO
FROM ${CUDA_BASE} AS openpi-server

ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1
COPY --from=ghcr.io/astral-sh/uv:0.4.30 /uv /uvx /bin/

RUN apt-get update && apt-get install -y --no-install-recommends \
        git git-lfs curl ca-certificates build-essential \
    && rm -rf /var/lib/apt/lists/*

ARG OPENPI_REF=main
RUN git clone --recurse-submodules --depth 1 --branch ${OPENPI_REF} \
        https://github.com/Physical-Intelligence/openpi.git /opt/openpi

WORKDIR /opt/openpi
RUN uv python install 3.11 && \
    GIT_LFS_SKIP_SMUDGE=1 uv sync && \
    GIT_LFS_SKIP_SMUDGE=1 uv pip install -e .

ENV OPENPI_DATA_HOME=/cache/openpi \
    XLA_PYTHON_CLIENT_MEM_FRACTION=0.9 \
    HF_HOME=/cache/huggingface

# 체크포인트는 첫 실행 때 gs://openpi-assets 에서 받아 /cache/openpi 에 남는다.
CMD ["sh", "-c", "uv run scripts/serve_policy.py --env LIBERO ${OPENPI_SERVER_ARGS}"]
