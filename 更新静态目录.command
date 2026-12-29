#!/bin/zsh
# 原地刷新静态 HTML 目录（先写临时文件再原子替换，旧文件不会残留）。
# 可通过环境变量覆盖来源目录与输出路径：
#   HTML_MANAGER_EXPORT_ROOT（默认 "$HOME/Documents"）
#   HTML_MANAGER_EXPORT_OUT（默认 "$library/00-HTML资料库目录.html"）
# 默认只刷新、不弹出浏览器；需要刷新后自动打开时加 --open；需要脱敏分享版时加 --shareable。
set -eu
open_after=0
shareable_args=()
for arg in "$@"; do
  case "$arg" in
    --open) open_after=1 ;;
    --shareable) shareable_args=(--shareable) ;;
    *) print -u2 '用法：更新静态目录.command [--open] [--shareable]'; exit 2 ;;
  esac
done
cd "${0:A:h}"
library="${HTML_MANAGER_EXPORT_ROOT:-$HOME/Documents}"
catalog_target="${HTML_MANAGER_EXPORT_OUT:-$library/00-HTML资料库目录.html}"
python3 manager.py export --root "$library" --state-dir "$HOME/.local/share/html-manager/static-export" --out "$catalog_target" --force "${shareable_args[@]}"
print "已原地刷新静态目录：$catalog_target"
if (( open_after )); then
  open "$catalog_target"
fi
