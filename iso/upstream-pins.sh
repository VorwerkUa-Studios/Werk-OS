#!/usr/bin/env bash

# shellcheck disable=SC2034
readonly VOID_PACKAGES_COMMIT="c3aaa84c4a60a8c9600691b9781b216f2a0941f5"
# shellcheck disable=SC2034
readonly VOID_MKLIVE_COMMIT="92e580a90a5e806649f95b772650f03a598c9f35"
# shellcheck disable=SC2034
readonly NVBROADCAST_FORK_COMMIT="ac6c3f7f0630927fc382a06d867dcd10b1b11509"

checkout_pinned_repository() {
	local repository_url="$1"
	local repository_dir="$2"
	local commit="$3"
	local origin
	local actual_commit

	if [[ ! "${commit}" =~ ^[0-9a-f]{40}$ ]]; then
		echo "ERROR: Invalid pinned commit for ${repository_url}." >&2
		return 1
	fi

	if [ -e "${repository_dir}" ]; then
		if [ ! -d "${repository_dir}/.git" ]; then
			echo "ERROR: ${repository_dir} exists but is not a Git checkout." >&2
			return 1
		fi
		origin="$(git -C "${repository_dir}" remote get-url origin)" || {
			echo "ERROR: Missing origin remote in ${repository_dir}." >&2
			return 1
		}
		if [ "${origin}" != "${repository_url}" ]; then
			echo "ERROR: Unexpected origin in ${repository_dir}: ${origin}" >&2
			return 1
		fi
	else
		mkdir -p "${repository_dir}"
		git -C "${repository_dir}" init
		git -C "${repository_dir}" remote add origin "${repository_url}"
	fi

	git -C "${repository_dir}" fetch --no-tags --depth=1 origin "${commit}"
	git -C "${repository_dir}" checkout --detach FETCH_HEAD
	actual_commit="$(git -C "${repository_dir}" rev-parse HEAD)"
	if [ "${actual_commit}" != "${commit}" ]; then
		echo "ERROR: Checked out ${actual_commit}; expected pinned commit ${commit}." >&2
		return 1
	fi
}
