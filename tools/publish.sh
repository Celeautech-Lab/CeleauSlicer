#!/usr/bin/env bash
# The two halves of .github/workflows/release.yml, which says when it runs.
#   publish.sh take    the files of the Build that succeeded on this commit, into release/
#   publish.sh put     onto the release of the tag, which then becomes the latest one
set -euo pipefail

files=(CeleauSlicer-Windows-x64-setup.exe CeleauSlicer-macOS-AppleSilicon.dmg CeleauSlicer-Linux-x64.tar.gz)
tag=$GITHUB_REF_NAME
fail() { echo "::error::$1"; exit 1; }

take() {
  version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' src/app_info.py)
  [ "$tag" = "v$version" ] || fail "The tag is $tag, but src/app_info.py says $version. Delete this release and its tag, then publish v$version"
  commit=$(git rev-parse HEAD)
  while :; do
    run=$(gh run list --repo "$GITHUB_REPOSITORY" --workflow build.yml --branch main --commit "$commit" --json databaseId,status,conclusion \
          --jq '([.[] | select(.conclusion == "success")][0].databaseId) // (if any(.[]; .status != "completed") then "wait" else "none" end)')
    case $run in
      wait) echo "$(date +%H:%M) the Build of this commit is not finished"; sleep "${PAUSE:-60}" ;;
      none) fail "No Build succeeded on main for this commit. Run it again (Actions > Build), then run this one again" ;;
      *) break ;;
    esac
  done
  rm -rf taken release
  gh run download "$run" --repo "$GITHUB_REPOSITORY" --dir taken
  mkdir release
  for file in "${files[@]}"; do
    [ -s "taken/$file/$file" ] || fail "The Build has no $file"
    mv "taken/$file/$file" release/
  done
  (cd release && sha256sum "${files[@]}" > SHA256SUMS.txt && cat SHA256SUMS.txt)
}

put() {
  state=$(gh release view "$tag" --repo "$GITHUB_REPOSITORY" --json isPrerelease,assets \
          --jq 'if .isPrerelease or (.assets | length) == 0 then "open" else "closed" end' || echo none)
  [ "$state" != closed ] || fail "$tag already has its files. A published version never changes: make a new one"
  if [ "$state" = none ]; then             # the tag came from git, not from the site
    gh release create "$tag" --repo "$GITHUB_REPOSITORY" --verify-tag --prerelease --title "CeleauSlicer $tag" --notes "The files are coming."
  fi
  gh release upload "$tag" release/* --repo "$GITHUB_REPOSITORY" --clobber
  gh release edit "$tag" --repo "$GITHUB_REPOSITORY" --title "CeleauSlicer $tag" --notes-file .github/release-notes.md --prerelease=false --latest
}

case ${1:-} in take | put) "$1" ;; *) sed -n '2,5p' "$0"; exit 2 ;; esac
