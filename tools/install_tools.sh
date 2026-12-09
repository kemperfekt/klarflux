#!/usr/bin/env bash
# Installs pinned CI tools and verifies each download against a pinned
# SHA-256 checksum before it is unpacked. Update version and checksum
# together; take the checksum from the release's checksums file.
#
# Usage: tools/install_tools.sh <install-dir>
set -euo pipefail

TRIVY_VERSION="0.77.0"
TRIVY_SHA256="c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6"

install_dir="${1:?usage: install_tools.sh <install-dir>}"
mkdir -p "$install_dir"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

archive="trivy_${TRIVY_VERSION}_Linux-64bit.tar.gz"
curl -fsSL --retry 3 -o "$work/$archive" \
  "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/${archive}"
echo "${TRIVY_SHA256}  $work/$archive" | sha256sum --check --status \
  || { echo "checksum mismatch: trivy ${TRIVY_VERSION}" >&2; exit 1; }
tar -xzf "$work/$archive" -C "$work" trivy
install -m 0755 "$work/trivy" "$install_dir/trivy"
"$install_dir/trivy" --version
