# Signierschlüssel

Der frühere Schlüssel lag offen im Repo. Seit Dezember 2026 wird jede APK
zusätzlich mit einem neuen Schlüssel signiert (Schlüsselwechsel nach
APK Signature Scheme v3, das Update klappt ohne Neuinstallation).

- `*-2026.p12` – neuer Schlüssel, mit AES-256 verschlüsselt
- Passwort: nur im GitHub-Secret `FOX_SIGN_PASSWORD`
  (Settings → Secrets and variables → Actions)
- `fox-sign.sh` – wird vom Build nach dem Bauen der APK aufgerufen

Ohne Secret bleibt die APK beim alten Schlüssel und der Build zeigt eine Warnung.
Wichtig: Sobald eine APK mit neuem Schlüssel installiert ist, muss das Secret
gesetzt bleiben – sonst lehnt Android spätere Updates ab.
