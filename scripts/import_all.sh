#!/bin/sh
# Regenerate all content from the Drupal dump (to 2012) + Octopress source (posts after 2012).
set -e
cd "$(dirname "$0")/.."
DUMP=${1:-../willthames.db}
OCTOPRESS=${2:-../octopress/source}

# Static assets first: the Drupal exporter checks image names against public/images
mkdir -p public/images public/data public/assets
cp -R "$OCTOPRESS/images/" public/images/
cp -R "$OCTOPRESS/_data/" public/data/
cp -R "$OCTOPRESS/assets/activity" public/assets/
# CloudMade tiles are long gone: use OpenStreetMap
sed -i.bak -e "s|http://{s}.tile.cloudmade.com/[^']*|https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png|" \
    -e "s|, Imagery &copy; <a href=\"http://cloudmade.com\">CloudMade</a>||" public/assets/activity/activity.js
rm public/assets/activity/activity.js.bak

# Only remove generated (top-level) files: hand-written content lives in subfolders,
# e.g. src/content/blog/2026/ and src/content/races/2020s/ (see scripts/new.mjs)
for c in blog pages races training; do
    [ -d src/content/$c ] && find src/content/$c -maxdepth 1 -name '*.md' -delete
done
uv run -q --with markdownify --with pyyaml python scripts/export_drupal.py "$DUMP"
uv run -q --with pyyaml python scripts/import_jekyll.py "$OCTOPRESS"
