# Translations by native speakers

One file per language: `om.json`, `ti.json`, `so.json` (and `am.json` for corrections to the Amharic
draft). Do not write these by hand: export a sheet, have a native speaker fill it in, then import it, which
checks every blank and that every phone screen fits:

    python -m finline.i18n export om > om.csv
    python -m finline.i18n import om om.csv
