#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KERNEL_TEMPLATE="${ROOT_DIR}/overlay/srcpkgs/linux-werkos/template"
SCX_TEMPLATE="${ROOT_DIR}/overlay/srcpkgs/scx-scheds/template"

current_kernel="$(sed -n 's/^version=//p' "${KERNEL_TEMPLATE}" | head -n 1)"
current_scx="$(sed -n 's/^version=//p' "${SCX_TEMPLATE}" | head -n 1)"
latest_kernel="$(curl -fsSL --retry 3 https://www.kernel.org/releases.json \
	| jq -er '[.releases[] | select(.moniker == "stable")][0].version')"
latest_scx="$(curl -fsSL --retry 3 https://api.github.com/repos/sched-ext/scx/releases/latest \
	| jq -er '.tag_name | sub("^v"; "")')"

for version in "${current_kernel}" "${current_scx}" "${latest_kernel}" "${latest_scx}"; do
	if [[ ! "${version}" =~ ^[0-9]+(\.[0-9]+){1,2}$ ]]; then
		echo "ERROR: Unexpected upstream version: ${version}" >&2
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
