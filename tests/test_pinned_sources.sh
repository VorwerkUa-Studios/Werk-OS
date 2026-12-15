#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "${TMP_ROOT}"' EXIT
ORIGIN="${TMP_ROOT}/origin"
SOURCE="${TMP_ROOT}/source"
CHECKOUT="${TMP_ROOT}/checkout"

git init --bare -q "${ORIGIN}"
git init -q "${SOURCE}"
git -C "${SOURCE}" config user.name "WerkOS test"
git -C "${SOURCE}" config user.email "test@example.invalid"
git -C "${SOURCE}" config core.autocrlf false
git -C "${SOURCE}" remote add origin "${ORIGIN}"
printf 'first\n' > "${SOURCE}/source.txt"
git -C "${SOURCE}" add source.txt
git -C "${SOURCE}" commit -q -m "first pinned source"
git -C "${SOURCE}" branch -M main
git -C "${SOURCE}" push -q -u origin main
PINNED_COMMIT="$(git -C "${SOURCE}" rev-parse HEAD)"
printf 'second\n' > "${SOURCE}/source.txt"
git -C "${SOURCE}" commit -q -am "advance upstream"
git -C "${SOURCE}" push -q origin main

# shellcheck source=iso/upstream-pins.sh
source "${ROOT_DIR}/iso/upstream-pins.sh"
checkout_pinned_repository "${ORIGIN}" "${CHECKOUT}" "${PINNED_COMMIT}"
ACTUAL_COMMIT="$(git -C "${CHECKOUT}" rev-parse HEAD)"
if [ "${ACTUAL_COMMIT}" != "${PINNED_COMMIT}" ]; then
	echo "ERROR: Checkout did not use the requested immutable commit." >&2
	exit 1
fi

if checkout_pinned_repository "${ORIGIN}" "${TMP_ROOT}/invalid" "main" >/dev/null 2>&1; then
	echo "ERROR: Invalid commit identifiers must be rejected." >&2
	exit 1
fi

echo "Pinned source checkout tests passed."
