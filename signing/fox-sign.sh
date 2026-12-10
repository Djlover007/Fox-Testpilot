#!/usr/bin/env bash
# Schlüsselwechsel für die APK (APK Signature Scheme v3 mit Lineage).
#
# Der alte Signierschlüssel lag offen im Repo. Deshalb wird die fertige APK hier
# zusätzlich mit einem neuen Schlüssel signiert: signing/<app>-2026.p12.
# Die Datei ist mit AES-256 verschlüsselt, das Passwort steht nur im
# GitHub-Secret FOX_SIGN_PASSWORD.
#
# - Android 9 und neuer prüft den neuen Schlüssel. Der alte Schlüssel beglaubigt
#   den neuen (Lineage), darum klappt das Update ohne Neuinstallation und die
#   App-Daten bleiben erhalten.
# - Sobald das Handy einmal eine APK mit neuem Schlüssel hat, nimmt es keine APK
#   mehr an, die nur mit dem alten (öffentlichen) Schlüssel signiert ist.
# - Ohne Secret bleibt die APK beim alten Schlüssel; dann läuft nur ein Probelauf
#   mit einem Wegwerf-Schlüssel, damit der Ablauf schon geprüft ist.
#
# Aufruf: fox-sign.sh <apk> <alter-keystore> <altes-passwort> <alter-alias> <neuer-keystore>
set -euo pipefail

APK=$1
OLD_KS=$2
OLD_PASS=$3
OLD_ALIAS=$4
NEW_KS=$5

SDK=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}
BT=$(ls -d "$SDK"/build-tools/* | sort -V | tail -1)
SIGNER="$BT/apksigner"
WORK=$(mktemp -d)
echo "apksigner: $("$SIGNER" --version) ($BT)"

# $1 = neuer Keystore, $2 = Ziel-APK; Passwort des neuen Keystores in NEW_PASS
sign_rotated() {
  "$SIGNER" rotate --out "$WORK/lineage.bin" \
    --old-signer --ks "$OLD_KS" --ks-pass "pass:$OLD_PASS" --ks-key-alias "$OLD_ALIAS" --key-pass "pass:$OLD_PASS" \
    --new-signer --ks "$1" --ks-type PKCS12 --ks-key-alias fox --ks-pass env:NEW_PASS
  "$SIGNER" sign \
    --ks "$OLD_KS" --ks-pass "pass:$OLD_PASS" --ks-key-alias "$OLD_ALIAS" --key-pass "pass:$OLD_PASS" \
    --next-signer --ks "$1" --ks-type PKCS12 --ks-key-alias fox --ks-pass env:NEW_PASS \
    --lineage "$WORK/lineage.bin" --rotation-min-sdk-version 28 \
    --out "$2" "$APK"
  "$BT/zipalign" -c 4 "$2"
  "$SIGNER" verify --verbose --print-certs "$2"
  "$SIGNER" lineage --in "$2" --print-certs -v
}

if [ -n "${FOX_SIGN_PASSWORD:-}" ]; then
  export NEW_PASS=$FOX_SIGN_PASSWORD
  sign_rotated "$NEW_KS" "$WORK/signed.apk"
  mv "$WORK/signed.apk" "$APK"
  echo "Neuer Schlüssel aktiv: $APK"
else
  echo "::warning::Secret FOX_SIGN_PASSWORD fehlt – die APK bleibt mit dem alten Schlüssel signiert."
  export NEW_PASS
  NEW_PASS=$(head -c 30 /dev/urandom | base64 | tr -dc 'A-Za-z0-9')
  keytool -genkeypair -keystore "$WORK/probe.p12" -storetype PKCS12 -alias fox \
    -keyalg RSA -keysize 2048 -validity 2 -dname "CN=Probelauf" \
    -storepass "$NEW_PASS" -keypass "$NEW_PASS" >/dev/null
  sign_rotated "$WORK/probe.p12" "$WORK/probe.apk"
  echo "Probelauf ok – mit gesetztem Secret wird der echte neue Schlüssel verwendet."
fi
rm -rf "$WORK"
