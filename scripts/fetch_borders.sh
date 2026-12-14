#!/bin/sh
# Historical border snapshots from https://github.com/aourednik/historical-basemaps (GPL-3.0), 3000 BCE to 2010.
set -e
cd "$(dirname "$0")/../raw" && mkdir -p hb
curl -s https://raw.githubusercontent.com/aourednik/historical-basemaps/master/index.json -o hb_index.json
python3 -c "import json; print('\n'.join(x['filename'] for x in json.load(open('hb_index.json'))['years'] if x['year'] >= -3000))" |
while read f; do curl -sf -o "hb/$f" "https://raw.githubusercontent.com/aourednik/historical-basemaps/master/geojson/$f" || echo "missing $f"; done
