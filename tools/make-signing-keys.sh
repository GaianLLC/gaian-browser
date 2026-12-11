#!/bin/bash
# Make Gaian's two update-signing keys, protected by a password you choose.
#
#   bash tools/make-signing-keys.sh
#
# The private keys go ONLY on the encrypted GaianStorage SSD:
#   /media/$USER/GaianStorage/gaian-signing/nssdb/  (GAIAN_SIGNING_SSD to change)
# Only their public halves come into the project (update-key/*.der); those are
# built into the browser so it accepts updates signed with either key.
#   key 1 "gaian-update-1": signs every update
#   key 2 "gaian-update-2": the spare, for if key 1 is ever lost or leaked
# You are asked for the new password twice, then for it again while the keys
# are made. Nothing here prints, saves or sends the password.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SSD="${GAIAN_SIGNING_SSD:-/media/$USER/GaianStorage}"
DB="$SSD/gaian-signing/nssdb"
BIN="$(ls -d "$HERE"/build/obj-gaian*/dist/bin | head -1)"   # certutil comes with the build
export LD_LIBRARY_PATH="$BIN"
CERTUTIL="$(command -v certutil || echo "$BIN/certutil")"

[ -d "$SSD" ] || { echo "The GaianStorage SSD isn't unlocked. Unlock it in Files, then run this again."; exit 1; }
if [ -e "$DB/cert9.db" ]; then
  echo "Keys already exist in $DB. Nothing changed."; exit 1
fi
mkdir -p "$DB" && chmod 700 "$SSD/gaian-signing" "$DB"

echo
echo "Step 1 of 3: choose the password that will protect Gaian's update keys."
echo "Use a long one you won't forget, and write it somewhere safe and offline."
"$CERTUTIL" -N -d "sql:$DB"

NOISE="$(mktemp)"; trap 'rm -f "$NOISE"' EXIT
for n in 1 2; do
  echo
  echo "Step $((n + 1)) of 3: making key $n (type the same password when asked)."
  head -c 2048 /dev/urandom > "$NOISE"
  "$CERTUTIL" -S -d "sql:$DB" -n "gaian-update-$n" -s "CN=Gaian browser update key $n, O=Gaian LLC" \
    -t ",,u" -x -k rsa -g 4096 -Z SHA384 -v 120 -z "$NOISE" --keyUsage digitalSignature >/dev/null
done

# The public halves, for the build (scripts/prepare.sh copies them into the updater)
"$CERTUTIL" -L -d "sql:$DB" -n gaian-update-1 -r > "$HERE/update-key/gaian_update_primary.der"
"$CERTUTIL" -L -d "sql:$DB" -n gaian-update-2 -r > "$HERE/update-key/gaian_update_secondary.der"
sha256sum "$HERE"/update-key/*.der > "$SSD/gaian-signing/public-halves.sha256"
echo
echo "Done. Private keys: $DB (on the SSD only)."
echo "Public halves: $HERE/update-key/ (built into the browser)."
echo "Next: make a second copy of $SSD/gaian-signing on your encrypted backup drive."
