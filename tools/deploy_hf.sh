#!/usr/bin/env bash
# push main to a hugging face docker space as one fresh commit.
# usage: tools/deploy_hf.sh <hf-username>/<space-name>
set -euo pipefail
space="${1:?usage: tools/deploy_hf.sh <hf-username>/<space-name>}"
root="$(git rev-parse --show-toplevel)"
tmp="$(mktemp -d)"
git -C "$root" worktree add -q --detach "$tmp" main
cleanup() { git -C "$root" worktree remove --force "$tmp"; git -C "$root" branch -q -D hf-deploy 2>/dev/null || true; }
trap cleanup EXIT
cd "$tmp"

# one commit with no history: hf rejects plain binary files anywhere in what you push
git checkout -q --orphan hf-deploy
git rm -q -r --cached assets/screenshots && rm -rf assets/screenshots

# spaces read their settings from the readme front matter
{ printf -- '---\ntitle: VoiceMap\nemoji: 🗺️\ncolorFrom: yellow\ncolorTo: gray\nsdk: docker\napp_port: 8000\npinned: false\n---\n\n'
  sed '/assets\/screenshots/d' README.md; } > README.hf && mv README.hf README.md
git add -A
git -c user.name="$(git -C "$root" config user.name)" -c user.email="$(git -C "$root" config user.email)" \
  commit -q -m "chore: deploy $(git -C "$root" rev-parse --short main)"
[ -n "${DRY_RUN:-}" ] && { git show --stat --format="%s" HEAD | tail -4; head -10 README.md; }
${DRY_RUN:+echo would run:} git push --force "https://huggingface.co/spaces/$space" HEAD:main
echo "pushed. app: https://${space/\//-}.hf.space"
