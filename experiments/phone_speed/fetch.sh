#!/bin/sh
# Download Pyodide and pydantic (about 9 MB) into pyodide/, which git ignores.
set -eu
cd "$(dirname "$0")"
v=314.0.8
mkdir -p pyodide
curl -fL -o pyodide/core.tar.bz2 \
    "https://github.com/pyodide/pyodide/releases/download/$v/pyodide-core-$v.tar.bz2"
echo "ff3e5f9d9bc8e98ff30b99515535fc24d375994f47a978c61975d653e162ca37  pyodide/core.tar.bz2" |
    shasum -a 256 -c
tar -xjf pyodide/core.tar.bz2 pyodide/pyodide.mjs pyodide/pyodide.asm.mjs \
    pyodide/pyodide.asm.wasm pyodide/pyodide-lock.json pyodide/python_stdlib.zip
rm pyodide/core.tar.bz2
# Pyodide checks these against the hashes in pyodide-lock.json when it loads.
# -R keeps their dates, so that Safari caches them.
cd pyodide
for f in pydantic-2.12.5-py3-none-any.whl \
    pydantic_core-2.41.5-cp314-cp314-pyemscripten_2026_0_wasm32.whl \
    annotated_types-0.7.0-py3-none-any.whl \
    typing_extensions-4.15.0-py3-none-any.whl \
    typing_inspection-0.4.2-py3-none-any.whl; do
    curl -fLRO "https://cdn.jsdelivr.net/pyodide/v$v/full/$f"
done
