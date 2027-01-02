#!/usr/bin/env bash
# Builds the Android engine (libbox) from the official sing-box source WITH OpenVPN.
# The engine the sing_box plugin downloads leaves OpenVPN out, so UDP, TCP, Stealth and
# WStunnel could not work with it. Flags follow the plugin's own scripts/build_libbox.sh.
#   usage: tool/build_core.sh <sing-box version> <output .aar>
# Needs Go, a JDK, and ANDROID_HOME / ANDROID_NDK_HOME.
set -euo pipefail

version="$1"
mkdir -p "$(dirname "$2")"
out="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
tags="with_gvisor,with_quic,with_wireguard,with_openvpn,with_utls,with_clash_api,badlinkname,tfogo_checklinkname0"

export GOTOOLCHAIN=auto
export PATH="$(go env GOPATH)/bin:$PATH"
go install github.com/sagernet/gomobile/cmd/gomobile@v0.1.13
go install github.com/sagernet/gomobile/cmd/gobind@v0.1.13

src="$(mktemp -d)/sing-box"
git clone --quiet --depth 1 --branch "v$version" https://github.com/SagerNet/sing-box.git "$src"
cd "$src"
go mod download
gomobile bind -v -o "$out" -target android/arm,android/arm64 -androidapi 24 \
  -javapkg=io.nekohasekai -libname=box -trimpath -buildvcs=false \
  -ldflags "-X github.com/sagernet/sing-box/constant.Version=$version -X runtime.godebugDefault=multipathtcp=0,tlssha1=1 -s -w -buildid= -checklinkname=0" \
  -tags "$tags" ./experimental/libbox

# the engine without OpenVPN carries this sentence instead of the code: never ship that one
if unzip -p "$out" jni/arm64-v8a/libbox.so | grep -a "OpenVPN is not included" > /dev/null; then
  echo "::error::The engine was built without OpenVPN."
  exit 1
fi
