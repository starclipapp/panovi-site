#!/bin/sh
# 公開前の確認ページ（パスワードつき）を作る。くわしくは tools/preview/make.py の先頭。
#   sh tools/preview.sh <枝> [slug ...]
# できたページは preview/<slug>-<ランダム>/ に置かれる。main に push するのは利用者の OK のあと。
set -eu
cd "$(dirname "$0")/.."
python3 tools/preview/make.py "$@"
