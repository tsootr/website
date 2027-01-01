#!/bin/sh
# Installs Tsootr on Linux: curl -fsSL https://tsootr.org/install.sh | sh
#
# It needs no administrator, and writes to two places:
#   ~/.local/share/tsootr/<version>   the compiler, the standard library and the documents
#   ~/.local/bin/tsootr               a link to the compiler
# To remove Tsootr, delete both.
#
# Settings:
#   TSOOTR_VERSION   the version, such as 0.0.2, instead of the newest one
#   TSOOTR_HOME      another folder instead of ~/.local/share/tsootr
#   TSOOTR_BIN       another folder instead of ~/.local/bin
#   TSOOTR_RELEASES  another address with the releases, to test this script
set -eu

fail() {
    echo "error: $1" >&2
    exit 1
}

# fetch <address> <file>
fetch() {
    if command -v curl > /dev/null; then
        curl -fsSL --retry 3 -o "$2" "$1"
    elif command -v wget > /dev/null; then
        wget -q -O "$2" "$1"
    else
        fail "this needs curl or wget"
    fi
}

# Everything is in a function, so that nothing runs if the download of this script breaks off.
main() {
    [ "$(uname -s)" = Linux ] || fail "Tsootr runs only on Linux so far, not on $(uname -s)"
    case "$(uname -m)" in
        x86_64 | amd64) ;;
        *) fail "Tsootr runs only on x86-64 so far, not on $(uname -m)" ;;
    esac
    for tool in tar gzip sha256sum mktemp; do
        command -v "$tool" > /dev/null || fail "this needs $tool"
    done
    if [ -z "${TSOOTR_HOME:-}" ] || [ -z "${TSOOTR_BIN:-}" ]; then
        [ -n "${HOME:-}" ] || fail "HOME isn't set"
    fi
    releases=${TSOOTR_RELEASES:-https://github.com/tsootr/lang/releases}
    home=${TSOOTR_HOME:-$HOME/.local/share/tsootr}
    bin=${TSOOTR_BIN:-$HOME/.local/bin}
    link=$bin/tsootr
    if [ -e "$link" ] && [ ! -L "$link" ]; then
        fail "$link is another program: move it away, or choose a folder with TSOOTR_BIN"
    fi

    mkdir -p "$home" "$bin"
    work=$(mktemp -d "$home/.new.XXXXXX")
    trap 'rm -rf "$work"' EXIT
    trap 'exit 1' HUP INT TERM

    version=${TSOOTR_VERSION:-}
    if [ -z "$version" ]; then
        fetch "$releases/latest/download/version" "$work/version" || fail "can't find the newest version at $releases"
        version=$(cat "$work/version")
    fi
    version=${version#v}
    case "$version" in
        '' | *[!0-9A-Za-z.-]* | .*) fail "\`$version\` isn't a version" ;;
    esac

    name=tsootr-$version-linux-x64
    echo "downloading Tsootr $version"
    for file in "$name.tar.gz" "$name.tar.gz.sha256"; do
        fetch "$releases/download/v$version/$file" "$work/$file" || fail "can't download $releases/download/v$version/$file"
    done
    (cd "$work" && sha256sum -c "$name.tar.gz.sha256" > /dev/null 2>&1) || fail "the download is damaged: try again"
    tar -xzf "$work/$name.tar.gz" -C "$work" --no-same-owner
    "$work/$name/bin/tsootr" version > /dev/null || fail "the compiler doesn't start on this computer"

    if [ -e "$home/$version" ]; then mv "$home/$version" "$work/old"; fi
    mv "$work/$name" "$home/$version"
    ln -sfn "$home/$version/bin/tsootr" "$link"

    echo "installed $("$link" version) in $home/$version"
    echo
    case ":$PATH:" in
        *":$bin:"*) ;;
        *)
            echo "$bin isn't in your PATH yet. Run this, and add it to the settings of your shell (such as ~/.profile):"
            echo
            echo "  export PATH=\"$bin:\$PATH\""
            echo
            ;;
    esac
    echo "A first program:"
    echo
    echo "  tsootr new hello && cd hello && tsootr run"
}

main
