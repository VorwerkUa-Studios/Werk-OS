#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "${TMP_ROOT}"' EXIT
FIXTURE="${TMP_ROOT}/repo"
FAKE_BIN="${TMP_ROOT}/bin"
GREG_KH_FINGERPRINT="647F28654894E3BD457199BE38DBBDC86092693E"

mkdir -p "${FIXTURE}/scripts" "${FIXTURE}/overlay/srcpkgs/linux-werkos" "${FAKE_BIN}"
cp "${ROOT_DIR}/scripts/update-kernel.sh" "${FIXTURE}/scripts/update-kernel.sh"

cat > "${FIXTURE}/overlay/srcpkgs/linux-werkos/template" <<'EOF'
version=7.3.8
revision=2
checksum=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
EOF

cat > "${FAKE_BIN}/curl" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

output=""
url=""
while [ "$#" -gt 0 ]; do
	case "$1" in
		-o)
			output="$2"
			shift 2
			;;
		*)
			url="$1"
			shift
			;;
	esac
done

case "${url}" in
	https://keys.openpgp.org/vks/v1/by-fingerprint/*)
		printf '%s' 'test-signing-key' > "${output}"
		;;
	https://cdn.kernel.org/*/linux-*.tar.xz)
		printf '%s' 'verified-kernel-data' > "${output}"
		;;
	https://cdn.kernel.org/*/linux-*.sign)
		printf '%s' 'test-signature' > "${output}"
		;;
	*)
		echo "Unexpected download URL: ${url}" >&2
		exit 1
		;;
esac
EOF

cat > "${FAKE_BIN}/gpg" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

if [[ "$*" == *"--import"* ]]; then
	[ "${MOCK_MISSING_KEY:-0}" = "0" ]
elif [[ "$*" == *"--list-keys"* ]]; then
	if [ "${MOCK_MISSING_KEY:-0}" = "0" ]; then
		printf 'fpr:::::::::%s:\n' "${GREG_KH_FINGERPRINT}"
	fi
elif [[ "$*" == *"--verify"* ]]; then
	cat >/dev/null
	case "${MOCK_VERIFY:-valid}" in
		valid)
			fingerprint="${MOCK_SIGNER_FINGERPRINT:-${GREG_KH_FINGERPRINT}}"
			printf '[GNUPG:] VALIDSIG %s 20261215 0 0 4 0 1 10 00 %s\n' \
				"${fingerprint}" "${fingerprint}"
			;;
		invalid)
			printf '[GNUPG:] BADSIG %s\n' "${GREG_KH_FINGERPRINT}"
			exit 1
			;;
		*)
			echo "Unexpected MOCK_VERIFY value" >&2
			exit 2
			;;
	esac
else
	echo "Unexpected gpg arguments: $*" >&2
	exit 2
fi
EOF

cat > "${FAKE_BIN}/xz" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
for input; do :; done
cat "${input}"
EOF

chmod 755 "${FAKE_BIN}/curl" "${FAKE_BIN}/gpg" "${FAKE_BIN}/xz"
export PATH="${FAKE_BIN}:${PATH}"
export GREG_KH_FINGERPRINT

run_update() {
	local mode="$1"
	local missing_key="$2"
	MOCK_VERIFY="${mode}" MOCK_MISSING_KEY="${missing_key}" \
		bash "${FIXTURE}/scripts/update-kernel.sh" 7.3.9
}

run_update valid 0
EXPECTED_CHECKSUM="$(printf '%s' 'verified-kernel-data' | sha256sum | awk '{print $1}')"
grep -qx 'version=7.3.9' "${FIXTURE}/overlay/srcpkgs/linux-werkos/template"
grep -qx 'revision=1' "${FIXTURE}/overlay/srcpkgs/linux-werkos/template"
grep -qx "checksum=${EXPECTED_CHECKSUM}" "${FIXTURE}/overlay/srcpkgs/linux-werkos/template"

cat > "${FIXTURE}/overlay/srcpkgs/linux-werkos/template" <<'EOF'
version=7.3.8
revision=2
checksum=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
EOF
if run_update invalid 0 >/dev/null 2>&1; then
	echo "ERROR: Invalid kernel signature was accepted." >&2
	exit 1
fi
grep -qx 'version=7.3.8' "${FIXTURE}/overlay/srcpkgs/linux-werkos/template"

if run_update valid 1 >/dev/null 2>&1; then
	echo "ERROR: Missing kernel signing key was accepted." >&2
	exit 1
fi
grep -qx 'version=7.3.8' "${FIXTURE}/overlay/srcpkgs/linux-werkos/template"

if MOCK_SIGNER_FINGERPRINT="0000000000000000000000000000000000000000" \
	run_update valid 0 >/dev/null 2>&1; then
	echo "ERROR: An unpinned kernel signing key was accepted." >&2
	exit 1
fi
grep -qx 'version=7.3.8' "${FIXTURE}/overlay/srcpkgs/linux-werkos/template"

echo "Kernel signature verification tests passed."
