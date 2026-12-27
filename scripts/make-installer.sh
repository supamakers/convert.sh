#!/bin/sh
# Generate one standalone installer for the three finished distribution ZIPs.
# Only distribute this file via a trusted channel. It contains the expected hashes.
set -eu
cd "$(dirname "$0")/../dist"
version=$(./convert.sh --version | cut -d' ' -f2)
case "$version" in ''|*[!0-9A-Za-z.-]*) echo 'Invalid version' >&2; exit 1 ;; esac
digest() {
    package="convert-sh-$version-$1.zip"
    if command -v sha256sum >/dev/null; then
        actual=$(sha256sum "$package")
    else
        actual=$(shasum -a 256 "$package")
    fi
    actual=${actual%% *}
    [ "${#actual}" = 64 ] && [ "$(cat "$package.sha256")" = "$actual  $package" ] || {
        echo "Check the release archive and digest for $package" >&2; exit 1
    }
    printf '%s' "$actual"
}
mac=$(digest darwin-arm64)
arm=$(digest linux-arm64)
x86=$(digest linux-x86_64)
name="convert-sh-$version-install.sh"
set -C
{
    printf '#!/bin/sh\n# convert.sh verified installer\nset -eu\nversion=%s\nmac=%s\narm=%s\nx86=%s\n' "$version" "$mac" "$arm" "$x86"
    cat <<'INSTALL'
install_release() {
    case "$(uname -s)-$(uname -m)" in
        Darwin-arm64) platform=darwin-arm64; expected=$mac ;;
        Linux-aarch64|Linux-arm64) platform=linux-arm64; expected=$arm ;;
        Linux-x86_64) platform=linux-x86_64; expected=$x86 ;;
        *) echo "Unsupported platform. Use the source build instructions." >&2; exit 1 ;;
    esac
    case "${1:-}" in
        -h|--help)
            echo "Usage: sh convert-sh-$version-install.sh [--codex] [--claude] [--skill-dir /absolute/skills]"
            echo "Use CONVERT_SH_ARCHIVE_DIR to install from a local directory only."
            exit 0 ;;
    esac
    file=convert-sh-$version-$platform.zip
    work=$(mktemp -d "${TMPDIR:-/tmp}/convert-sh.XXXXXXXX")
    trap 'rm -rf "$work"' EXIT
    trap 'exit 1' HUP INT TERM
    archive=$work/package.zip
    if [ -n "${CONVERT_SH_ARCHIVE_DIR:-}" ]; then
        cp "$CONVERT_SH_ARCHIVE_DIR/$file" "$archive"
    elif [ -f "$0" ] && [ -f "$(dirname "$0")/$file" ]; then
        cp "$(dirname "$0")/$file" "$archive"
    else
        url="https://github.com/supamakers/convert.sh/releases/download/v$version/$file"
        curl -q --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
            --connect-timeout 20 --max-time 180 --output "$archive" "$url" || {
            echo "Cannot download $file. Put the matching ZIP next to this installer for offline use." >&2
            exit 1
        }
    fi
    if command -v sha256sum >/dev/null; then
        actual=$(sha256sum "$archive")
    else
        actual=$(shasum -a 256 "$archive")
    fi
    if [ "${actual%% *}" != "$expected" ]; then
        echo "SHA-256 mismatch for $file. Installation cancelled." >&2
        exit 1
    fi
    unzip -q "$archive" -d "$work/extracted"
    "$work/extracted/install.sh" "$@"
}
install_release "$@"
INSTALL
} > "$name"
chmod 755 "$name"
printf 'dist/%s\n' "$name"
