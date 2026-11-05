#!/bin/sh
# Downloads the pinned inputs into data/ and verifies them. Safe to rerun.
set -eu
cd "$(dirname "$0")"
mkdir -p data/evalplus
if [ ! -d data/reflexion/.git ]; then
  git clone -q https://github.com/noahshinn/reflexion data/reflexion
fi
git -C data/reflexion checkout -q 218cf0e
fetch() {
  [ -f "data/evalplus/$2.gz" ] || curl -sSL -o "data/evalplus/$2.gz" "$1"
  echo "$3  data/evalplus/$2.gz" | shasum -a 256 -c - >/dev/null
  gunzip -kf "data/evalplus/$2.gz"
}
fetch https://github.com/evalplus/humanevalplus_release/releases/download/v0.1.10/HumanEvalPlus-OriginFmt.jsonl.gz HumanEvalPlus-OriginFmt.jsonl daa7661c8189924068069b0872a440b491edb60f8bdf431d5957adc88d18bae5
fetch https://github.com/evalplus/mbppplus_release/releases/download/v0.2.0/MbppPlus-OriginFmt.jsonl.gz MbppPlus-OriginFmt.jsonl 7a5aec547b134fa297ee6c45f829298aa3f58de02547b8d8a5c3d85d9cb10efc
echo "data ok"
