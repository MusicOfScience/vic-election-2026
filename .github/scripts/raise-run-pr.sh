#!/usr/bin/env bash
# Raise a forecast run as a pull request, used by the weekly forecast workflows.
#
#   raise-run-pr.sh BRANCH TITLE TAG SUMMARY_FILE PATH...
#
# TAG is empty for a weekly run. The script is safe to run more than once for the same BRANCH,
# so a backup schedule slot or a re-run never pushes twice:
#   - a pull request already exists for BRANCH (open, merged or closed): nothing to do;
#   - BRANCH was pushed but its pull request was never opened (e.g. Actions was not allowed to
#     open pull requests at the time): open it from the branch as it stands;
#   - otherwise: commit PATH..., push BRANCH (and TAG), and open the pull request.
set -euo pipefail

branch="$1"; title="$2"; tag="$3"; summary="$4"; shift 4
repo="${GITHUB_REPOSITORY:?}"
owner="${GITHUB_REPOSITORY_OWNER:?}"

open_pr() {
  local body="$1"
  if ! gh pr create --base main --head "$branch" --title "$title" --body-file "$body"; then
    cat <<EOF
::error::The run was pushed to the branch $branch, but GitHub refused to open the pull request.
The usual cause is the repository setting that stops GitHub Actions from creating pull requests.
To allow it: Settings > Actions > General > Workflow permissions > tick "Allow GitHub Actions to
create and approve pull requests" > Save. Then re-run this workflow and it will open the pull
request from the branch, or open it by hand:
  ${GITHUB_SERVER_URL:-https://github.com}/$repo/compare/main...$branch
EOF
    exit 1
  fi
}

if git ls-remote --exit-code --heads origin "$branch" >/dev/null; then
  prs="$(gh api "repos/$repo/pulls?head=$owner:$branch&state=all" --jq 'length')"
  if [[ "$prs" != "0" ]]; then
    echo "A pull request for $branch already exists; nothing to do."
    exit 0
  fi
  echo "$branch was pushed earlier but has no pull request; opening it now."
  if [[ ! -s "$summary" ]]; then
    summary="$(mktemp)"
    echo "Opened from the branch \`$branch\`, which an earlier run of this workflow pushed." > "$summary"
  fi
  open_pr "$summary"
  exit 0
fi

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git switch -c "$branch"
git add -A -- "$@"
git commit -m "$title"
git push origin "$branch"
if [[ -n "$tag" ]]; then
  if git ls-remote --exit-code --tags origin "refs/tags/$tag" >/dev/null; then
    echo "::warning::The tag $tag already exists on GitHub; it was left as it is."
  else
    git tag -a "$tag" -m "$title"
    git push origin "$tag"
  fi
fi
open_pr "$summary"
