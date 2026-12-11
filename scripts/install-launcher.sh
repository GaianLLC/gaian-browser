#!/bin/bash
# Put a "Gaian" button in this computer's app menu, with the Gaian logo.
# It opens the Gaian built on this laptop. Only touches your own home folder.
#   scripts/install-launcher.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$HERE/build/obj-gaian/dist/bin/gaian"
for s in 16 24 32 48 64 128 256; do
  mkdir -p "$HOME/.local/share/icons/hicolor/${s}x${s}/apps"
  cp "$HERE/branding/gaian/default$s.png" "$HOME/.local/share/icons/hicolor/${s}x${s}/apps/gaian.png"
done
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/gaian.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Gaian
GenericName=Web Browser
Comment=Browse with Gaian Search, no tracking
Exec="$BIN" %u
Icon=gaian
Terminal=false
Categories=Network;WebBrowser;
MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;
StartupNotify=true
StartupWMClass=gaian-esr
Actions=new-window;new-private-window;

[Desktop Action new-window]
Name=New Window
Exec="$BIN" --new-window %u

[Desktop Action new-private-window]
Name=New Private Window
Exec="$BIN" --private-window %u
DESK
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
echo "Gaian is in the app menu."
