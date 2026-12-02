#!/usr/bin/env bash
set -euo pipefail

test "$GITHUB_REPOSITORY" = Boves556/healthmeal
test "$(cat reports/release/source-sha)" = "$GITHUB_SHA"
test "$(cat reports/release/source-run)" = "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT"
(cd reports/release && sha256sum -c images.sha256)
[[ "$VERSION" =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]]
docker load -i reports/release/images.tar.gz
prefix="ghcr.io/${GITHUB_REPOSITORY,,}"
sha_tag="sha-$GITHUB_SHA"

for image in backend frontend postgres; do
  package="healthmeal-$image"
  endpoint="/users/$GITHUB_REPOSITORY_OWNER/packages/container/$package"
  metadata=$(gh api "$endpoint")
  jq -e --arg repo "$GITHUB_REPOSITORY" '.visibility == "private" and .repository.full_name == $repo' <<< "$metadata"
  gh api --paginate "$endpoint/versions?per_page=100" |
    jq -es --arg version "$VERSION" --arg revision "$sha_tag" \
      'all(.[]; type == "array") and all(.[][] | .metadata.container.tags[]; . != $version and . != $revision)'
  test "$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$package:local")" = linux/amd64
done

printf '%s' "$GH_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
trap 'docker logout ghcr.io' EXIT
: > reports/release/digests.txt
for image in backend frontend postgres; do
  target="$prefix-$image"
  for tag in "$sha_tag" "$VERSION"; do
    docker tag "healthmeal-$image:local" "$target:$tag"
    output=$(docker push "$target:$tag")
    printf '%s\n' "$output"
    digest=$(awk '/digest: sha256:/ {for(i=1;i<NF;i++) if ($i=="digest:") print $(i+1)}' <<< "$output")
    [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
    if [[ "$tag" == "$sha_tag" ]]; then
      verified_digest=$digest
    else
      test "$digest" = "$verified_digest"
    fi
    printf '%s:%s %s@%s\n' "$target" "$tag" "$target" "$digest" >> reports/release/digests.txt
  done
done
