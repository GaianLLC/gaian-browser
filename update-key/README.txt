Gaian browser: the keys that sign its updates
=============================================

Only the PUBLIC halves live here:
  gaian_update_primary.der      key 1 ("gaian-update-1"): signs every update
  gaian_update_secondary.der    key 2 ("gaian-update-2"): the spare
They are built into the browser's updater (scripts/prepare.sh copies them in),
so a Gaian browser accepts only update files signed with one of these two keys.

The PRIVATE keys are never in this folder. They are on the encrypted
GaianStorage SSD, protected by a password only the owner knows:
  /media/<you>/GaianStorage/gaian-signing/nssdb/
made by tools/make-signing-keys.sh (the owner types the password; nothing stores it).
Signing an update asks for that password each time.

Keep a second copy of /media/<you>/GaianStorage/gaian-signing/ on the
encrypted backup drive. If both copies were lost, installed Gaian browsers
could only be updated with the spare key; if that were lost too, people would
have to download a new Gaian by hand.

If key 1 is ever leaked: stop signing with it, sign the next update with key 2,
and in that update build in a new pair, so key 1 is no longer accepted.

The first keys (2026-12-05) had no password and sat in this folder; they were
retired on 2026-12-11 to the SSD (gaian-signing-retired-2026-12-05/) and must
never be used.
