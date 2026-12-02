#!/usr/bin/env bash
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y bubblewrap
id
unshare -Ur id
bwrap --unshare-user --ro-bind / / --proc /proc /usr/bin/true
python -m venv "$RUNNER_TEMP/qwen-venv"
source "$RUNNER_TEMP/qwen-venv/bin/activate"
echo "$VIRTUAL_ENV/bin" >> "$GITHUB_PATH"
echo "VIRTUAL_ENV=$VIRTUAL_ENV" >> "$GITHUB_ENV"
python -m pip install --disable-pip-version-check --quiet --upgrade 'pip>=26.2.2' uv
cd "$GITHUB_WORKSPACE/source"
args=(-e '.[dev,test,full]' 'setuptools<82' 'certifi>=2026.10.19' 'dbt-core==1.11.9' -r plugins/bundle/cloudpaw/requirements.txt -r plugins/provider/local-llamacpp/requirements.txt)
if [ "$#" -eq 1 ]; then args+=(-c "$1"); fi
uv pip install "${args[@]}"
python -V
bwrap --version
