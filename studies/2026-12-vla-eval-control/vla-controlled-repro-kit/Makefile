# VLA 통제 재현 실험 — 자주 쓰는 명령
#
#   make test        CPU 에서 전체 파이프라인 검증 (네트워크·GPU 불필요)
#   make smoke       mock 백엔드로 러너→JSONL→카드→분석→LaTeX 를 한 번에 확인
#   make dryrun      18셀 계획과 예상 GPU 시간만 출력
#   make package     배포용 zip + MANIFEST.json 생성
#   make check       GPU 서버에서 이미지/환경 점검
#
# 이미지 빌드는 MuJoCo 버전별로 한 번씩:
#   make build-openpi MUJOCO_VERSION=3.2.6

PYTHON ?= python3
MUJOCO_VERSION ?= 3.2.6

.PHONY: help test smoke dryrun analysis package check build-openpi build-oft build-smolvla run openpi-server clean

help:
	@sed -n '2,16p' Makefile

test:
	$(PYTHON) -m pytest -q tests

smoke:
	rm -rf runs/smoke
	$(PYTHON) src/eval_libero_controlled.py --grid smoke --backend mock --out runs/smoke
	$(PYTHON) src/analyze_causal_effects.py runs/smoke --recalibrate

dryrun:
	$(PYTHON) src/eval_libero_controlled.py --grid core --dry-run

analysis:
	$(PYTHON) src/analyze_causal_effects.py runs/* --recalibrate || true

package:
	$(PYTHON) scripts/make_package.py

check:
	$(PYTHON) scripts/check_env.py --expect-mujoco $(MUJOCO_VERSION) --render --checkpoints

build-openpi:
	MUJOCO_VERSION=$(MUJOCO_VERSION) docker compose --profile openpi build eval-openpi

build-oft:
	MUJOCO_VERSION=$(MUJOCO_VERSION) docker compose --profile oft build eval-oft

build-smolvla:
	MUJOCO_VERSION=$(MUJOCO_VERSION) docker compose --profile smolvla build eval-smolvla

openpi-server:
	docker compose --profile openpi up -d openpi-server

run:
	MUJOCO_VERSION=$(MUJOCO_VERSION) ./src/run_matrix.sh --grid core

clean:
	rm -rf runs .pytest_cache __pycache__ src/__pycache__ src/reprokit/__pycache__ tests/__pycache__
