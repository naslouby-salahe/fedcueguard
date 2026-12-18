#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EDGE_DIR="${ROOT_DIR}/outputs/edge"
BUILD_DIR="$(mktemp -d)"
trap 'rm -rf "${BUILD_DIR}"' EXIT

if [[ ! -d "${EDGE_DIR}" ]]; then
    echo "Missing ${EDGE_DIR}; run 'uv run fedcueguard edge' first" >&2
    exit 1
fi

gcc -O3 -std=c99 -Wall -Wextra -Werror "${ROOT_DIR}/docs/edge/compact_bench.c" -o "${BUILD_DIR}/compact_bench" -lm
gcc -O3 -std=c99 -Wall -Wextra -Werror "${ROOT_DIR}/docs/edge/forest_bench.c" -o "${BUILD_DIR}/forest_bench" -lm

checked=0
for win_file in "${EDGE_DIR}"/windows_*.bin; do
    base="$(basename "${win_file}" .bin)"
    tag="${base#windows_}"
    for cycles_tag in compact_3c:3: compact_2c:2: adaptive_3c:3:adaptive; do
        IFS=: read -r model cycles flavor <<< "${cycles_tag}"
        bin_file="${EDGE_DIR}/${model}_${tag}.bin"
        ref_file="${EDGE_DIR}/${model}_${tag}.ref"
        out="$("${BUILD_DIR}/compact_bench" "${bin_file}" "${cycles}" "${win_file}" "${ref_file}" ${flavor})"
        echo "${tag} ${model}: ${out}"
        ram="$(echo "${out}" | sed -n 's/.*ram_bytes=\([0-9]*\).*/\1/p')"
        limit=$(( cycles == 2 ? 5000 : 8192 ))
        if [[ -z "${ram}" || "${ram}" -ge "${limit}" ]]; then
            echo "Compact RAM bound exceeded for ${model}_${tag}: ${ram}" >&2
            exit 1
        fi
        checked=$((checked + 1))
    done
    for model in forest_10 forest_16; do
        bin_file="${EDGE_DIR}/${model}_${tag}.bin"
        ref_file="${EDGE_DIR}/${model}_${tag}.ref"
        out="$("${BUILD_DIR}/forest_bench" "${bin_file}" "${win_file}" "${ref_file}")"
        echo "${tag} ${model}: ${out}"
        checked=$((checked + 1))
    done
done

if [[ "${checked}" -eq 0 ]]; then
    echo "No edge fixtures found under ${EDGE_DIR}" >&2
    exit 1
fi
echo "Verified ${checked} edge fixture binaries."
