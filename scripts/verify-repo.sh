#!/usr/bin/env bash
# Validate WerkOS scripts, templates, and configs
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ERRORS=0

echo "==> Checking for CRLF line endings..."
while IFS= read -r -d '' file; do
	if grep -q $'\r' "$file" 2>/dev/null; then
		echo "ERROR: CRLF detected in $file" >&2
		ERRORS=$((ERRORS + 1))
	fi
done < <(find "${ROOT_DIR}" -maxdepth 5 -type f \( -name '*.sh' -o -name 'template' -o -name 'run' -o -name 'werkos-multimedia-setup' -o -name 'werkos-software' -o -name '*.conf' -o -name '*.config' \) -print0)

echo "==> Checking shell script syntax..."
for script in \
	"${ROOT_DIR}/installer/werkos-install.sh" \
	"${ROOT_DIR}/iso/build-overlay.sh" \
	"${ROOT_DIR}/iso/build-iso.sh" \
	"${ROOT_DIR}/iso/upstream-pins.sh" \
	"${ROOT_DIR}/scripts/update-kernel.sh" \
	"${ROOT_DIR}/scripts/check-upstream-updates.sh" \
	"${ROOT_DIR}/scripts/publish-xbps-repo.sh" \
	"${ROOT_DIR}/tests/test_pinned_sources.sh" \
	"${ROOT_DIR}/tests/test_update_kernel.sh" \
	"${ROOT_DIR}/tests/test_update_notify.sh" \
	"${ROOT_DIR}/configs/bin/werkos-multimedia-setup" \
	"${ROOT_DIR}/scripts/verify-repo.sh"; do
	bash -n "${script}"
done

for shscript in \
	"${ROOT_DIR}/configs/runit/werkos-zram/run" \
	"${ROOT_DIR}/configs/runit/werkos-scx/run" \
	"${ROOT_DIR}/configs/sbctl/99-werkos-sbctl" \
	"${ROOT_DIR}/configs/bin/werkos-snapshot" \
	"${ROOT_DIR}/configs/bin/werkos-update" \
	"${ROOT_DIR}/configs/bin/werkos-update-notify" \
	"${ROOT_DIR}/configs/bin/werkos-game" \
	"${ROOT_DIR}/configs/bin/werkos-secureboot" \
	"${ROOT_DIR}/configs/bin/werkos-software" \
	"${ROOT_DIR}/configs/bin/werkos-control-session" \
	"${ROOT_DIR}/configs/desktop/labwc/autostart" \
	"${ROOT_DIR}/configs/desktop/openbox/autostart"; do
	sh -n "${shscript}"
done
bash "${ROOT_DIR}/tests/test_pinned_sources.sh"
bash "${ROOT_DIR}/tests/test_update_kernel.sh"
bash "${ROOT_DIR}/tests/test_update_notify.sh"

echo "==> Checking WerkOS Python utilities..."
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' \
	"${ROOT_DIR}/configs/bin/werkos-control"
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' \
	"${ROOT_DIR}/configs/bin/werkos-control-system"
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' \
	"${ROOT_DIR}/configs/bin/werkos-install-gui"
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' \
	"${ROOT_DIR}/configs/bin/werkos-panel-manager"
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' \
	"${ROOT_DIR}/configs/bin/werkos_software.py"
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' \
	"${ROOT_DIR}/configs/bin/werkos_software_ui.py"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s "${ROOT_DIR}/tests" -p 'test_*.py'

echo "==> Checking xbps-src templates (xbps-src sources templates in bash)..."
for tmpl in "${ROOT_DIR}"/overlay/srcpkgs/*/template; do
	bash -n "${tmpl}"
	for req in pkgname version revision short_desc maintainer license; do
		if ! grep -q "^${req}=" "${tmpl}"; then
			echo "ERROR: Missing '${req}=' in ${tmpl}" >&2
			ERRORS=$((ERRORS + 1))
		fi
	done
done

if command -v shellcheck >/dev/null 2>&1; then
	echo "==> Running shellcheck..."
	shellcheck -S warning \
		"${ROOT_DIR}/installer/werkos-install.sh" \
		"${ROOT_DIR}/iso/build-overlay.sh" \
		"${ROOT_DIR}/iso/build-iso.sh" \
		"${ROOT_DIR}/iso/upstream-pins.sh" \
		"${ROOT_DIR}/scripts/update-kernel.sh" \
		"${ROOT_DIR}/scripts/check-upstream-updates.sh" \
		"${ROOT_DIR}/tests/test_pinned_sources.sh" \
		"${ROOT_DIR}/tests/test_update_kernel.sh" \
		"${ROOT_DIR}/tests/test_update_notify.sh" \
		"${ROOT_DIR}/scripts/verify-repo.sh" \
		"${ROOT_DIR}/configs/runit/werkos-zram/run" \
		"${ROOT_DIR}/configs/runit/werkos-scx/run" \
		"${ROOT_DIR}/configs/sbctl/99-werkos-sbctl" \
		"${ROOT_DIR}/configs/bin/werkos-snapshot" \
		"${ROOT_DIR}/configs/bin/werkos-update" \
		"${ROOT_DIR}/configs/bin/werkos-update-notify" \
		"${ROOT_DIR}/configs/bin/werkos-game" \
		"${ROOT_DIR}/configs/bin/werkos-secureboot" \
		"${ROOT_DIR}/configs/bin/werkos-software" \
		"${ROOT_DIR}/configs/bin/werkos-multimedia-setup" \
		"${ROOT_DIR}/configs/bin/werkos-control-session"
fi

if command -v xmllint >/dev/null 2>&1; then
	echo "==> Validating XML configs..."
	xmllint --noout "${ROOT_DIR}/configs/desktop/labwc/rc.xml"
	xmllint --noout "${ROOT_DIR}/configs/desktop/openbox/rc.xml"
fi

if [ "${ERRORS}" -gt 0 ]; then
	echo "FAILED with ${ERRORS} error(s)." >&2
	exit 1
fi

echo "==> All WerkOS repository checks passed!"
