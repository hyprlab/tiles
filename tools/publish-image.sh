#!/usr/bin/env bash
# Build the Docker image for a tagged version and push it to Docker Hub.
#
#   tools/publish-image.sh 2.0.0          # pushes :2.0.0, :2.0 and :latest
#   DRY_RUN=1 tools/publish-image.sh 2.0.0
#                                         # builds and uploads both images, but
#                                         # prints the tags' index, changing none
#   ARM_RUN=123 tools/publish-image.sh 2.0.0
#                                         # takes arm64 from that run, one
#                                         # started by hand (gh workflow run)
#
# Builds from the tag, not the working tree, so what is pushed is exactly what
# was released. linux/amd64 is built here; linux/arm64 is built on GitHub's
# ARM machines by .github/workflows/arm-image.yml, which the tag's push starts,
# and downloaded from that run. GitHub holds no Docker Hub login: both images
# are pushed from here, by digest, and then joined under the release's tags.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${1:?usage: tools/publish-image.sh X.Y.Z}"
TAG="v$VERSION"
IMAGE="${IMAGE:-hyprlab/tiles}"
# Its name until 2.0.0. Installs that still pull it get every release too.
FORMER_IMAGE="${FORMER_IMAGE-hyprlab/homepage-gui}"
BUILDER="${BUILDER:-tiles-builder}"
WORKFLOW=arm-image.yml

git rev-parse -q --verify "refs/tags/$TAG" >/dev/null || { echo "no tag $TAG" >&2; exit 1; }
tagged=$(git show "$TAG:app.py" | sed -n 's/^APP_VERSION = "\(.*\)"/\1/p')
[ "$tagged" = "$VERSION" ] || { echo "$TAG carries APP_VERSION $tagged, not $VERSION" >&2; exit 1; }
[[ "$VERSION" != *-* ]] || { echo "Tiles has no prerelease channel; $VERSION is not a release version." >&2; exit 1; }
[ -n "${ARM_RUN:-}" ] || git show "$TAG:.github/workflows/$WORKFLOW" >/dev/null 2>&1 \
    || { echo "$TAG predates .github/workflows/$WORKFLOW: its arm64 image can't be built on GitHub." >&2; exit 1; }

# A docker-container builder: it can push by digest and read an OCI layout.
if ! docker buildx inspect "$BUILDER" >/dev/null 2>&1; then
    echo "Creating buildx builder $BUILDER (one-time)"
    docker buildx create --name "$BUILDER" --driver docker-container >/dev/null
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/src" "$work/layout" "$work/empty"
git archive "$TAG" | tar -x -C "$work/src"
by_digest="type=image,name=$IMAGE,push-by-digest=true,name-canonical=true,push=true"
digest_of() { python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["containerimage.digest"])' "$1"; }

commit=$(git rev-parse "$TAG^{commit}")

echo "==> linux/amd64, built here from $TAG"
docker buildx build --builder "$BUILDER" --platform linux/amd64 \
    --label "org.opencontainers.image.version=$VERSION" \
    --label "org.opencontainers.image.revision=$commit" \
    --label "org.opencontainers.image.source=https://github.com/$IMAGE" \
    --output "$by_digest" --metadata-file "$work/amd64.json" "$work/src"
amd64=$(digest_of "$work/amd64.json")

echo "==> linux/arm64, built on GitHub"
run=${ARM_RUN:-}
# GitHub lists the run some seconds after the tag's push, and a cached amd64
# build is done sooner than that.
for _ in $(seq 12); do
    [ -z "$run" ] || break
    run=$(gh run list --workflow "$WORKFLOW" --commit "$commit" --event push --limit 1 --json databaseId -q '.[0].databaseId')
    [ -n "$run" ] || sleep 5
done
[ -n "$run" ] || { echo "No $WORKFLOW run for $TAG: was the tag pushed? (gh workflow run $WORKFLOW --ref $TAG)" >&2; exit 1; }
echo "    $(gh run view "$run" --json url -q .url)"
while [ "$(gh run view "$run" --json status -q .status)" != completed ]; do sleep 20; done
if [ "$(gh run view "$run" --json conclusion -q .conclusion)" != success ]; then
    echo "The arm64 build failed: gh run view $run --log-failed" >&2
    exit 1
fi
gh run download "$run" -n image-arm64 -D "$work"
tar -x -C "$work/layout" -f "$work/tiles-arm64.tar"
built=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["manifests"][0]["digest"])' "$work/layout/index.json")
# Pushed as it was built: FROM the downloaded image and nothing else, so
# nothing runs for arm64 here.
echo "FROM arm64" | docker buildx build --builder "$BUILDER" --platform linux/arm64 \
    --build-context "arm64=oci-layout://$work/layout@$built" -f - \
    --output "$by_digest" --metadata-file "$work/arm64.json" "$work/empty"
arm64=$(digest_of "$work/arm64.json")

minor="${VERSION%.*}"
tags=()
for name in $IMAGE $FORMER_IMAGE; do
    tags+=(-t "$name:$VERSION" -t "$name:$minor" -t "$name:latest")
done
echo "==> ${tags[*]//-t /}"
dry=()
[ "${DRY_RUN:-0}" = 1 ] && dry=(--dry-run)
docker buildx imagetools create --builder "$BUILDER" "${dry[@]}" "${tags[@]}" \
    "$IMAGE@$amd64" "$IMAGE@$arm64"
[ "${DRY_RUN:-0}" = 1 ] && { echo "Dry run: no tag changed."; exit 0; }

platforms=$(docker buildx imagetools inspect "$IMAGE:$VERSION" --format '{{json .Manifest}}' \
    | python3 -c 'import json, sys; print(" ".join(sorted(m["platform"]["os"] + "/" + m["platform"]["architecture"] for m in json.load(sys.stdin)["manifests"] if m.get("platform", {}).get("os") != "unknown")))')
[ "$platforms" = "linux/amd64 linux/arm64" ] || { echo "$IMAGE:$VERSION has $platforms" >&2; exit 1; }
echo "Pushed: ${tags[*]//-t /} ($platforms)"
