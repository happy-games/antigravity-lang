#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 companion/build.py
app="dist/Antigravity Lang.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp dist/Antigravity-Lang-Offline.html "$app/Contents/Resources/index.html"
cp dist/controls.json companion/desktop/icon.icns LICENSE "$app/Contents/Resources/"
cp companion/Info.plist "$app/Contents/"
plutil -lint "$app/Contents/Info.plist"
for arch in arm64 x86_64; do
    xcrun swiftc -swift-version 5 -O -target "$arch-apple-macosx13.0" companion/main.swift -o "dist/helper-$arch"
done
xcrun lipo -create dist/helper-arm64 dist/helper-x86_64 -output "$app/Contents/MacOS/Companion"
xcrun lipo -verify_arch arm64 x86_64 "$app/Contents/MacOS/Companion"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
ditto -c -k --keepParent "$app" dist/Antigravity-Lang-macOS-Preview.zip
