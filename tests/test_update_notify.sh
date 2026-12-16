#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEST_DIR="$(mktemp -d)"
trap 'rm -rf "${TEST_DIR}"' EXIT

mkdir -p "${TEST_DIR}/bin" "${TEST_DIR}/home"
export HOME="${TEST_DIR}/home"
export XDG_CACHE_HOME="${TEST_DIR}/cache"
export NOTIFY_LOG="${TEST_DIR}/notifications"
export PATH="${TEST_DIR}/bin:${PATH}"

cat > "${TEST_DIR}/bin/xbps-install" <<'STUB'
#!/bin/sh
case "$*" in
	"-M -n -u -S -R "*) ;;
	*) exit 99 ;;
esac
printf '%s\n' "demo-1 update x86_64 repo 1 1"
STUB
cat > "${TEST_DIR}/bin/notify-send" <<'STUB'
#!/bin/sh
printf '%s\n' "$*" | tr '\n' ' ' >> "${NOTIFY_LOG}"
printf '\n' >> "${NOTIFY_LOG}"
STUB
chmod +x "${TEST_DIR}/bin/xbps-install" "${TEST_DIR}/bin/notify-send"

bash "${ROOT_DIR}/configs/bin/werkos-update-notify" --once
bash "${ROOT_DIR}/configs/bin/werkos-update-notify" --once
[ "$(wc -l < "${NOTIFY_LOG}")" -eq 1 ]
grep -q "demo-1" "${NOTIFY_LOG}"

cat > "${TEST_DIR}/bin/xbps-install" <<'STUB'
#!/bin/sh
exit 0
STUB
chmod +x "${TEST_DIR}/bin/xbps-install"
bash "${ROOT_DIR}/configs/bin/werkos-update-notify" --once
[ ! -e "${XDG_CACHE_HOME}/werkos/available-updates" ]

echo "Update notification tests passed."
