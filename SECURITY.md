# FuelFinder security notes

## Local Oracle

The disclosed application-user password was rotated; only ignored local
profiles were updated. The old password remains in Git history and must never
be reused. No history rewrite or cloud credential change was performed.

The existing `oraxe` container now publishes 1521 and 5500 only on 127.0.0.1.
Its existing `oradata` volume and all seven table row counts were preserved.
`tools/harden_local_oracle.py` performs an explicit local-only rotation and
port migration. Run it only when another rotation is intended. It never prints
credentials and refuses cloud URLs or an unexpected data volume.
