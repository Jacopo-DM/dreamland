#!/bin/sh
# Copies element_51's built canvas into examples/graph/element_51/ and makes
# its page load stand_in.js first. Run it from any folder.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
from="$root/../204_element_51/src/element_51/web"
to="$here/element_51"

for name in index.html element_51_web.js element_51_web_bg.wasm; do
    if [ ! -f "$from/$name" ]; then
        echo "error: $from/$name is missing. Build the canvas in ../204_element_51 first." >&2
        exit 1
    fi
done

mkdir -p "$to"
cp "$from/element_51_web.js" "$from/element_51_web_bg.wasm" "$to/"
# No `sed -i`: its syntax differs between macOS and Linux.
sed 's|<head>|<head><script src="../stand_in.js"></script>|' \
    "$from/index.html" >"$to/index.html"

# sed changes nothing when the page has no plain <head> tag, so check.
if ! grep -q '<script src="../stand_in.js"></script>' "$to/index.html"; then
    echo "error: $from/index.html has no plain <head> tag, so stand_in.js was not added." >&2
    exit 1
fi
