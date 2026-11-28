#!/usr/bin/env bash
# Redeploy Briefcase to its Hugging Face Docker Space.
#
#   hf auth login                         # once, with a write token
#   deploy/huggingface/deploy.sh          # from the repository root
#   DRY_RUN=1 deploy/huggingface/deploy.sh   # stage only, print the folder, upload nothing
#
# Stages a self-contained Space repo in a temp folder: the committed code, judgements/ and results/
# at HEAD (git archive, so uncommitted edits are NOT shipped), this folder's Dockerfile and Space card,
# and the data + pages zips of one GitHub release.  Then uploads it; files on the Space that are not
# in the bundle are deleted, so the Space mirrors HEAD.  The Space rebuilds on its own (~1 min).
set -euo pipefail

SPACE=${SPACE:-beSaif/briefcase}
RELEASE=${RELEASE:-data-2026-11-27}
REPO=${REPO:-beSaif/briefcase}            # GitHub repo holding the data release
HERE=deploy/huggingface

[ -f "$HERE/Dockerfile" ] || { echo "run from the repository root"; exit 1; }
git diff --quiet HEAD -- src judgements results pyproject.toml uv.lock \
  || echo "note: uncommitted changes in src/ judgements/ results/ are not deployed (only HEAD is)"

STAGE=$(mktemp -d "${TMPDIR:-/tmp}/briefcase-space.XXXXXX")
[ -n "${DRY_RUN:-}" ] || trap 'rm -rf "$STAGE"' EXIT

echo "== staging $(git rev-parse --short HEAD) in $STAGE"
git archive HEAD pyproject.toml uv.lock src judgements results LICENSE | tar -x -C "$STAGE"
cp "$HERE/Dockerfile" "$STAGE/Dockerfile"
cp "$HERE/space-card.md" "$STAGE/README.md"
# The Hub stores large and binary files (results/triage.jsonl, the .mp4/.webp assets) in LFS/Xet, and
# an unchanged file keeps that storage on a re-upload.  Unless .gitattributes lists it, the Space
# builder checks out the LFS pointer text instead of the file (`suva db init` then fails on it, and
# assets break).  So list every non-empty binary file and every file over 1 MB.  Listing a file the
# Hub stores normally is harmless: git-lfs passes non-pointer content through unchanged.
{
  printf '%s filter=lfs diff=lfs merge=lfs -text\n' '*.zip' '*.jsonl' '*.csv'
  (cd "$STAGE" && find . -type f ! -name '*.zip' ! -name .gitattributes | sed 's|^\./||' | sort |
    while IFS= read -r f; do
      [ -s "$f" ] || continue
      if [ "$(wc -c < "$f")" -gt 1000000 ] || ! grep -Iq . "$f"; then
        printf '%s filter=lfs diff=lfs merge=lfs -text\n' "${f// /[[:space:]]}"
      fi
    done)
} > "$STAGE/.gitattributes.tmp"
mv "$STAGE/.gitattributes.tmp" "$STAGE/.gitattributes"

echo "== data zips of release $RELEASE"
gh release download "$RELEASE" -R "$REPO" --pattern 'suva-*.zip' --dir "$STAGE"
ls -l "$STAGE"/suva-*.zip

if [ -n "${DRY_RUN:-}" ]; then
  echo "dry run: bundle left in $STAGE"
  exit 0
fi

echo "== uploading to space $SPACE"
hf upload "$SPACE" "$STAGE" . --repo-type space --delete '*' \
  --commit-message "Deploy $(git rev-parse --short HEAD), data $RELEASE"
echo "building: https://huggingface.co/spaces/$SPACE  (app: https://$(echo "$SPACE" | tr '/' '-' | tr '[:upper:]' '[:lower:]').hf.space)"
echo "follow with: hf spaces logs $SPACE --build"
