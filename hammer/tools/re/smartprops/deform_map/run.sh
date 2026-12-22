#!/bin/sh
# run.sh <map.vpk> <map.vmap> <folder with the addon's compiled smartprops/>: dumps Valve's geometry and compares ours.
D="$(cd "$(dirname "$0")" && pwd)"; J="$1.jsonl"
(cd "$D/world_dump" && dotnet build -c Release -v q -nologo | grep -E "error" | sort -u; dotnet run -c Release --no-build -- "$1" > "$J") && node "$D/compare.ts" "$2" "$J" "$3"
