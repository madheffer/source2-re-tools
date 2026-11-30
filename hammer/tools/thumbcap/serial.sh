#!/bin/bash
# serial.sh: one qrenderdoc at a time; each job: <capture-suffix> <script> <outdir-or-file> KEY=VAL...
S=/c/Users/User/AppData/Local/Temp/claude/45f3d26f81286907/3bff2345-f29b-4bd8-92ba-357f06525688/scratchpad
R="C:/Program Files/RenderDoc/qrenderdoc.exe"
cd $S/rdc
while read -r cap script out rest; do
  [ -z "$cap" ] && continue
  taskkill //F //IM qrenderdoc.exe > /dev/null 2>&1; sleep 2
  mkdir -p "$(dirname "$out")"
  echo "start $cap $script $out $rest $(date +%T)"
  env RDC_IN=$S/batch/run/cubehost_2026.11.30_14.33_capture$cap.rdc RDC_OUT=$out $rest timeout 600 "$R" --python $script
  echo "end $? $(date +%T)"
done
taskkill //F //IM qrenderdoc.exe > /dev/null 2>&1
