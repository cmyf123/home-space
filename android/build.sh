#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="${ANDROID_HOME:?Set ANDROID_HOME}"
tools="$sdk/build-tools/35.0.0"
platform="$sdk/platforms/android-35/android.jar"
mkdir -p build
out=$(mktemp -d "$PWD/build/work.XXXXXXXX")
mkdir "$out/classes"
"$tools/aapt2" compile --dir res -o "$out/resources.zip"
"$tools/aapt2" link -I "$platform" --manifest AndroidManifest.xml --java "$out" \
    -o "$out/app.apk" "$out/resources.zip"
java -m jdk.compiler/com.sun.tools.javac.Main -encoding UTF-8 -source 8 -target 8 \
    -bootclasspath "$platform:$tools/core-lambda-stubs.jar" -d "$out/classes" \
    src/cn/home/space/*.java "$out/cn/home/space/R.java"
"$tools/d8" --lib "$platform" --min-api 26 --output "$out" "$out"/classes/cn/home/space/*.class
(cd "$out" && zip -q app.apk classes.dex)
"$tools/zipalign" -f 4 "$out/app.apk" "$out/aligned.apk"
key="${HOME_SPACE_KEY:-$PWD/build/home.jks}"
if [[ ! -f "$key" ]]; then
    if [[ -n "${HOME_SPACE_KEY:-}" ]]; then echo "Missing signing key" >&2; exit 1; fi
    keytool -genkeypair -keystore "$key" -alias home -keyalg RSA -keysize 3072 \
        -validity 10000 -dname "CN=Home Space" -storepass:env HOME_SPACE_STORE_PASS
fi
"$tools/apksigner" sign --ks "$key" --ks-pass env:HOME_SPACE_STORE_PASS \
    --out build/home-space.apk "$out/aligned.apk"
"$tools/apksigner" verify --verbose --print-certs build/home-space.apk
