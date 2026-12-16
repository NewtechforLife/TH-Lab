#!/usr/bin/env bash
# =============================================================================
# 통제 재현 실험 일괄 실행
# -----------------------------------------------------------------------------
# 하는 일
#   1) 매트릭스에서 셀 목록과 예상 비용을 계산한다 (어디서나, GPU 없이).
#   2) MuJoCo 버전별로 이미지를 한 번씩만 빌드한다.
#   3) 버전·백엔드별로 셀을 돌린다(π0.5 는 정책 서버를 먼저 띄운다).
#   4) 끝나면 분석과 LaTeX 표를 만든다.
#
# 사용
#   ./src/run_matrix.sh --dry-run                        # 계획만
#   ./src/run_matrix.sh                                  # core 18셀 (docker)
#   ./src/run_matrix.sh --cells S00,S05,S08              # 일부만
#   ./src/run_matrix.sh --mujoco 3.2.6 --no-analysis     # 한 버전만
#   ./src/run_matrix.sh --mode local --cells S00         # 이미지 밖(호스트)에서
#
# 전제
#   docker 모드: nvidia-container-toolkit, docker compose v2.
#   local 모드 : 각 스택이 설치된 파이썬 환경(README 참고), π0.5 는 서버를 직접 띄울 것.
# =============================================================================
set -euo pipefail

KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${KIT_ROOT}"

GRID="core"
CELLS=""
MODE="docker"
RUN_ID=""
DRY=0
BUILD=1
ANALYSIS=1
MAX_EPISODES=""
MUJOCO_FILTER=""
PYTHON="${PYTHON:-python3}"

usage() { sed -n '2,26p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --grid) GRID="$2"; shift 2 ;;
    --cells) CELLS="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --run-id) RUN_ID="$2"; shift 2 ;;
    --max-episodes) MAX_EPISODES="$2"; shift 2 ;;
    --mujoco) MUJOCO_FILTER="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    --no-build) BUILD=0; shift ;;
    --no-analysis) ANALYSIS=0; shift ;;
    --python) PYTHON="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage; exit 2 ;;
  esac
done

if [[ -z "${RUN_ID}" ]]; then
  RUN_ID="vla-controlled-repro-v1-$(date +%Y%m%dT%H%M%S)"
fi

PLAN_DIR="runs/${RUN_ID}"
mkdir -p "${PLAN_DIR}"
PLAN="${PLAN_DIR}/plan.json"

echo "== plan ==============================================================="
SELECT_ARGS=(--grid "${GRID}" --run-id "${RUN_ID}")
if [[ -n "${CELLS}" ]]; then SELECT_ARGS+=(--cell "${CELLS}"); fi
"${PYTHON}" src/eval_libero_controlled.py "${SELECT_ARGS[@]}" --dry-run

"${PYTHON}" src/eval_libero_controlled.py "${SELECT_ARGS[@]}" --dry-run --plan-json "${PLAN}" > /dev/null
echo "plan written: ${PLAN}"

if [[ "${DRY}" -eq 1 ]]; then
  echo "(dry run: stopping before any build or GPU work)"
  exit 0
fi

# ---------------------------------------------------------------- helpers
wait_for_port() {
  local host="$1" port="$2" tries="${3:-60}"
  for _ in $(seq 1 "${tries}"); do
    if "${PYTHON}" - "$host" "$port" <<'PY'
import socket, sys
host, port = sys.argv[1], int(sys.argv[2])
s = socket.socket()
s.settimeout(1.0)
try:
    s.connect((host, port))
except OSError:
    sys.exit(1)
finally:
    s.close()
sys.exit(0)
PY
    then return 0; fi
    sleep 2
  done
  return 1
}

profile_for() { case "$1" in openpi) echo openpi ;; oft) echo oft ;; smolvla) echo smolvla ;; *) echo "" ;; esac; }
service_for() { case "$1" in openpi) echo eval-openpi ;; oft) echo eval-oft ;; smolvla) echo eval-smolvla ;; *) echo "" ;; esac; }

# ---------------------------------------------------------------- cell work list
WORK="$(mktemp)"
trap 'rm -f "${WORK}"' EXIT

"${PYTHON}" - "${PLAN}" "${MUJOCO_FILTER}" > "${WORK}" <<'PY'
import json, sys
plan = json.load(open(sys.argv[1], encoding="utf-8"))
want_version = sys.argv[2] if len(sys.argv) > 2 else ""
rows = []
for cell in plan["cells"]:
    if want_version and cell["mujoco_version"] != want_version:
        continue
    rows.append((cell["mujoco_version"], cell["backend_effective"], cell["cell_id"]))
rows.sort()
for row in rows:
    print("\t".join(row))
PY

if [[ ! -s "${WORK}" ]]; then
  echo "no cell selected (filter: mujoco='${MUJOCO_FILTER}')" >&2
  exit 2
fi

echo "== cells =============================================================="
cat "${WORK}"

# ---------------------------------------------------------------- run
SERVER_STARTED=0
BUILT=""

if [[ "${MODE}" == "docker" ]]; then
  # π0.5 정책 서버는 MuJoCo 와 무관하므로 한 번만 띄운다.
  if grep -q "	openpi$" "${WORK}"; then
    echo "== starting openpi policy server ======================================"
    if [[ "${BUILD}" -eq 1 ]]; then
      docker compose --profile openpi build openpi-server
    fi
    docker compose --profile openpi up -d openpi-server
    SERVER_STARTED=1
    if ! wait_for_port 127.0.0.1 8000 90; then
      echo "policy server did not open port 8000 — see: docker compose logs openpi-server" >&2
      exit 3
    fi
  fi
fi

while IFS=$'\t' read -r MJ BACKEND CELLID; do
  [[ -z "${MJ}" ]] && continue
  echo
  echo "== ${CELLID}  (mujoco ${MJ}, ${BACKEND}) ======================================="

  EXTRA=()
  if [[ -n "${MAX_EPISODES}" ]]; then EXTRA+=(--max-episodes "${MAX_EPISODES}"); fi

  if [[ "${MODE}" == "docker" ]]; then
    PROFILE="$(profile_for "${BACKEND}")"
    SERVICE="$(service_for "${BACKEND}")"
    if [[ -z "${SERVICE}" ]]; then
      echo "no compose service for backend ${BACKEND}" >&2; exit 2
    fi
    if [[ "${BUILD}" -eq 1 && "${BUILT}" != *"${MJ}-${BACKEND}"* ]]; then
      echo "building image for mujoco ${MJ}, backend ${BACKEND}"
      MUJOCO_VERSION="${MJ}" docker compose --profile "${PROFILE}" build "${SERVICE}"
      BUILT="${BUILT} ${MJ}-${BACKEND}"
    fi
    MUJOCO_VERSION="${MJ}" docker compose --profile "${PROFILE}" run --rm -T "${SERVICE}" \
      python src/eval_libero_controlled.py --cell "${CELLID}" --run-id "${RUN_ID}" \
      --out "/kit/runs/${RUN_ID}" "${EXTRA[@]}"
  else
    "${PYTHON}" src/eval_libero_controlled.py --cell "${CELLID}" --run-id "${RUN_ID}" \
      --out "${PLAN_DIR}" "${EXTRA[@]}"
  fi
done < "${WORK}"

if [[ "${SERVER_STARTED}" -eq 1 ]]; then
  docker compose --profile openpi stop openpi-server || true
fi

# ---------------------------------------------------------------- analysis
if [[ "${ANALYSIS}" -eq 1 ]]; then
  echo
  echo "== analysis ==========================================================="
  if [[ "${MODE}" == "docker" ]]; then
    docker compose --profile analysis run --rm -T analysis \
      python src/analyze_causal_effects.py "/kit/runs/${RUN_ID}" --recalibrate
  else
    "${PYTHON}" src/analyze_causal_effects.py "${PLAN_DIR}" --recalibrate
  fi
  echo "tables: ${PLAN_DIR}/analysis/tables/  (causal_tables.tex 가 진입점)"
fi
