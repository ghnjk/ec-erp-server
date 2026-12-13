#!/usr/bin/env bash
set -euo pipefail

# 发布前端静态产物：
#   1. 检测 erp_static 是否有未提交改动（默认只在有改动时构建）
#   2. 进入 erp_static 执行 npm run build
#   3. 清理 static/ 下的旧产物（保留运行期 static/print/）
#   4. 将 erp_static/dist 的内容拷贝到 static/
#
# 用法：
#   ./release_static.sh            # 仅当 erp_static 有改动时构建并发布
#   ./release_static.sh --force    # 强制构建并发布
#   ./release_static.sh --help

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$SCRIPT_DIR/erp_static"
STATIC_DIR="$SCRIPT_DIR/static"
DIST_DIR="$FRONTEND_DIR/dist"
RUNTIME_KEEP_DIR="print"

FORCE=0

usage() {
  cat <<'EOF'
用法: ./release_static.sh [选项]

选项:
  -f, --force   忽略“前端无改动”检测，强制构建并发布
  -h, --help    显示帮助

说明:
  - 仅当 git 工作区中 erp_static/ 有改动（含已暂存）时才构建；
  - 构建产物来自 erp_static/dist，发布到 static/；
  - 清理 static/ 时会保留运行期目录 static/print/。
EOF
}

for arg in "$@"; do
  case "$arg" in
    -f|--force)
      FORCE=1
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "未知参数: $arg" >&2
      usage >&2
      exit 2
      ;;
  esac
done

log() {
  printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"
}

die() {
  log "ERROR: $*" >&2
  exit 1
}

[[ -d "$FRONTEND_DIR" ]] || die "找不到前端目录: $FRONTEND_DIR"
[[ -f "$FRONTEND_DIR/package.json" ]] || die "找不到 $FRONTEND_DIR/package.json"
command -v npm >/dev/null 2>&1 || die "未找到 npm，请先安装 Node.js/npm"
[[ -d "$FRONTEND_DIR/node_modules" ]] || die "缺少 $FRONTEND_DIR/node_modules，请先执行: cd erp_static && npm install"

if [[ "$FORCE" -ne 1 ]]; then
  if ! git -C "$SCRIPT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    die "当前目录不是 git 仓库，无法检测前端改动；请使用 --force"
  fi

  frontend_changes="$(git -C "$SCRIPT_DIR" status --porcelain -- erp_static || true)"
  if [[ -z "$frontend_changes" && -f "$STATIC_DIR/index.html" ]]; then
    log "erp_static 无改动，跳过构建。如需强制发布请加 --force。"
    exit 0
  fi

  if [[ -n "$frontend_changes" ]]; then
    log "检测到 erp_static 改动："
    printf '%s\n' "$frontend_changes"
  else
    log "static/index.html 不存在，执行首次构建。"
  fi
fi

log "开始构建前端（erp_static）..."
rm -rf "$DIST_DIR"
(
  cd "$FRONTEND_DIR"
  npm run build
)
[[ -f "$DIST_DIR/index.html" ]] || die "构建产物缺失: $DIST_DIR/index.html"

log "清理 static/ 旧产物（保留 static/$RUNTIME_KEEP_DIR/）..."
mkdir -p "$STATIC_DIR"
find "$STATIC_DIR" -mindepth 1 -maxdepth 1 ! -name "$RUNTIME_KEEP_DIR" -exec rm -rf {} +

log "拷贝 $DIST_DIR -> $STATIC_DIR ..."
cp -R "$DIST_DIR/." "$STATIC_DIR/"

log "发布完成。请检查并提交 static/ 下的变更："
git -C "$SCRIPT_DIR" status --short -- static || true
