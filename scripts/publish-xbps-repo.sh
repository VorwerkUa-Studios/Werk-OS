#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
	echo "Usage: publish-xbps-repo.sh PRIVATE_KEY INPUT_DIR OUTPUT_DIR" >&2
	exit 2
fi

PRIVATE_KEY="$1"
INPUT_DIR="$2"
OUTPUT_DIR="$3"
CHANNEL="${WERKOS_REPO_CHANNEL:-current}"
ARCH="${WERKOS_ARCH:-x86_64}"

if [ ! -s "${PRIVATE_KEY}" ]; then
	echo "ERROR: XBPS repository private key is missing or empty." >&2
	exit 1
fi

command -v xbps-rindex >/dev/null 2>&1 || {
	echo "ERROR: xbps-rindex is required." >&2
	exit 1
}

REPO_DIR="${OUTPUT_DIR}/${CHANNEL}/${ARCH}"
mkdir -p "${REPO_DIR}"

for package in "${INPUT_DIR}"/*.xbps; do
	[ -e "${package}" ] || continue
	PACKAGE_SIZE="$(wc -c < "${package}")"
	if [ "${PACKAGE_SIZE}" -gt 104857600 ]; then
		echo "==> Skipping repository package over GitHub Pages 100 MB limit: $(basename "${package}")"
		continue
	fi
	cp -f "${package}" "${REPO_DIR}/"
done

if ! ls "${REPO_DIR}"/*.xbps >/dev/null 2>&1; then
	echo "ERROR: No XBPS packages found in ${INPUT_DIR}." >&2
	exit 1
fi

xbps-rindex --privkey "${PRIVATE_KEY}" --sign-pkg \
	"${REPO_DIR}"/*.xbps

xbps-rindex --privkey "${PRIVATE_KEY}" --add \
	"${REPO_DIR}"/*.xbps

xbps-rindex --privkey "${PRIVATE_KEY}" \
	--signedby "WerkOS Repository Signing <updates@werkos>" \
	--sign "${REPO_DIR}"

openssl rsa -in "${PRIVATE_KEY}" -pubout -out "${REPO_DIR}/werkos-repo.pub" 2>/dev/null
sha256sum "${REPO_DIR}/werkos-repo.pub" | awk '{print $1}' > "${REPO_DIR}/werkos-repo.pub.sha256"

echo "==> Signed XBPS repository ready at ${REPO_DIR}"
