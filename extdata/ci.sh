#!/bin/sh
# CI helper for the extdata bundle. Used by the workflows; see README.md.
#
#   ci.sh fetch     put the published bundle for the current inputs in dist/,
#                   or fail if there is none
#   ci.sh build     as fetch, but build the bundle if none is published
#   ci.sh publish   build the bundle and publish it as release extdata-<hash>,
#                   unless that release exists
#
# Needs `gh` with a token in GH_TOKEN; `publish` needs contents: write.
set -eu
cd "$(dirname "$0")"

hash=$(./hash.sh)
tag="extdata-$hash"
asset="extdata-$hash.tar.gz"

in_dist() {
	[ -f dist/manifest.json ] && grep -q "\"hash\": \"$hash\"" dist/manifest.json
}

download() {
	if in_dist; then
		echo "extdata $hash: already in dist/"
	elif gh release download "$tag" --pattern "$asset" --dir tmp --clobber 2>/dev/null; then
		echo "extdata $hash: downloaded release $tag"
		rm -rf dist
		mkdir -p dist
		tar -xzf "tmp/$asset" -C dist
	else
		return 1
	fi
}

case "${1:-}" in
fetch)
	if ! download; then
		echo "extdata $hash: no release $tag. The extdata workflow publishes it" >&2
		echo "when extdata/ changes on main, and may still be running." >&2
		exit 1
	fi
	;;
build)
	if ! download; then
		echo "extdata $hash: no release $tag, building"
		make all
	fi
	;;
publish)
	if gh release view "$tag" >/dev/null 2>&1; then
		echo "extdata $hash: release $tag already exists"
		exit 0
	fi
	make all
	mkdir -p tmp
	tar -czf "tmp/$asset" -C dist .
	# --latest=false: these are data bundles, not app releases, and must never
	# become the repository's "Latest" release.
	gh release create "$tag" "tmp/$asset" dist/manifest.json \
		--title "extdata $hash" \
		--notes "Ontology bundle for the app, built from extdata/ (see extdata/README.md). Not an app release." \
		--latest=false
	echo "extdata $hash: published release $tag"
	;;
*)
	echo "usage: $0 fetch|build|publish" >&2
	exit 2
	;;
esac
