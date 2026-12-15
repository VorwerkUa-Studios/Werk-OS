#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KERNEL_TEMPLATE="${ROOT_DIR}/overlay/srcpkgs/linux-werkos/template"
SCX_TEMPLATE="${ROOT_DIR}/overlay/srcpkgs/scx-scheds/template"
# shellcheck source=iso/upstream-pins.sh
source "${ROOT_DIR}/iso/upstream-pins.sh"

current_kernel="$(sed -n 's/^version=//p' "${KERNEL_TEMPLATE}" | head -n 1)"
current_scx="$(sed -n 's/^version=//p' "${SCX_TEMPLATE}" | head -n 1)"
latest_kernel="$(curl -fsSL --retry 3 https://www.kernel.org/releases.json \
	| jq -er '[.releases[] | select(.moniker == "stable")][0].version')"
latest_scx="$(curl -fsSL --retry 3 https://api.github.com/repos/sched-ext/scx/releases/latest \
	| jq -er '.tag_name | sub("^v"; "")')"
latest_void_packages="$(curl -fsSL --retry 3 https://api.github.com/repos/void-linux/void-packages/commits/master \
	| jq -er '.sha')"
latest_void_mklive="$(curl -fsSL --retry 3 https://api.github.com/repos/void-linux/void-mklive/commits/master \
	| jq -er '.sha')"

for version in "${current_kernel}" "${current_scx}" "${latest_kernel}" "${latest_scx}"; do
	if [[ ! "${version}" =~ ^[0-9]+(\.[0-9]+){1,2}$ ]]; then
		echo "ERROR: Unexpected upstream version: ${version}" >&2
		exit 1
	fi
done
for commit in "${VOID_PACKAGES_COMMIT}" "${VOID_MKLIVE_COMMIT}" \
	"${latest_void_packages}" "${latest_void_mklive}"; do
	if [[ ! "${commit}" =~ ^[0-9a-f]{40}$ ]]; then
		echo "ERROR: Unexpected upstream commit: ${commit}" >&2
		exit 1
	fi
done

is_newer() {
	local newest
	newest="$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n 1)"
	[ "$1" != "$2" ] && [ "${newest}" = "$1" ]
}

updates=""
if is_newer "${latest_kernel}" "${current_kernel}"; then
	updates+="- **linux-werkos**: ${current_kernel} → ${latest_kernel} ([kernel.org](https://www.kernel.org/))"$'\n'
fi
if is_newer "${latest_scx}" "${current_scx}"; then
	updates+="- **scx-scheds**: ${current_scx} → ${latest_scx} ([upstream releases](https://github.com/sched-ext/scx/releases))"$'\n'
fi
if [ "${latest_void_packages}" != "${VOID_PACKAGES_COMMIT}" ]; then
	updates+="- **void-packages build base**: ${VOID_PACKAGES_COMMIT:0:12} → ${latest_void_packages:0:12} ([upstream commits](https://github.com/void-linux/void-packages/commits/master))"$'\n'
fi
if [ "${latest_void_mklive}" != "${VOID_MKLIVE_COMMIT}" ]; then
	updates+="- **void-mklive build tool**: ${VOID_MKLIVE_COMMIT:0:12} → ${latest_void_mklive:0:12} ([upstream commits](https://github.com/void-linux/void-mklive/commits/master))"$'\n'
fi

if [ -z "${updates}" ]; then
	echo "No newer stable releases found for tracked WerkOS source packages."
else
	printf '%s\n' "## Stable upstream package updates to review" "${updates}"
fi

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
	if [ -n "${updates}" ]; then
		printf '%s\n' "## Stable upstream package updates to review" "${updates}" \
			>> "${GITHUB_STEP_SUMMARY}"
	else
		echo "No newer stable releases found for tracked WerkOS source packages." \
			>> "${GITHUB_STEP_SUMMARY}"
	fi
fi

if [ -n "${GITHUB_OUTPUT:-}" ]; then
	delimiter="UPSTREAM_UPDATES_$(date +%s)"
	{
		printf 'updates<<%s\n' "${delimiter}"
		printf '%s\n' "${updates}"
		printf '%s\n' "${delimiter}"
	} >> "${GITHUB_OUTPUT}"
fi
