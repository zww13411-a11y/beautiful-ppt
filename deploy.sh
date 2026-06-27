#!/bin/bash
# beautiful-ppt deploy — 打包为可部署的静态站点
#
# 用法:
#   bash deploy.sh demo.html -o dist/
#   bash deploy.sh demo.html --serve    (打包 + 预览)

set -euo pipefail

usage() {
  cat <<EOF
用法: $(basename "$0") <input.html> [-o <output-dir>] [--serve] [--open]

参数:
  input.html      输入的 HTML 文件 (必备)
  -o <dir>        输出目录 (默认: ./dist)
  --serve         打包后启动预览服务器
  --open          自动打开浏览器 (需要 --serve)
  --no-echarts    不内联 ECharts (使用 CDN 引用)
  -h, --help      显示帮助

EOF
  exit 0
}

INPUT=""
OUTDIR=""
SERVE=false
OPEN=false
NO_ECHARTS=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    -o) OUTDIR="$2"; shift 2 ;;
    --serve) SERVE=true; shift ;;
    --open) OPEN=true; shift ;;
    --no-echarts) NO_ECHARTS=true; shift ;;
    -h|--help) usage ;;
    -*)
      echo "❌ 未知参数: $1"
      usage
      ;;
    *)
      INPUT="$1"
      shift
      ;;
  esac
done

if [ -z "$INPUT" ]; then
  echo "❌ 请指定输入 HTML 文件"
  usage
fi

if [ ! -f "$INPUT" ]; then
  echo "❌ 文件不存在: $INPUT"
  exit 1
fi

OUTDIR="${OUTDIR:-dist}"
mkdir -p "$OUTDIR"

INPUT_NAME="$(basename "$INPUT")"
INPUT_DIR="$(cd "$(dirname "$INPUT")" && pwd)"

echo "📦 打包: $INPUT → $OUTDIR/"

# Copy the main HTML
cp "$INPUT" "$OUTDIR/index.html"

# Check ECharts
if [ "$NO_ECHARTS" = false ]; then
  echo "ℹ️  使用 CDN ECharts (--no-echarts 可禁用)"
fi

# Create a basic 404 page
cat > "$OUTDIR/404.html" << 'EOF'
<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>页面未找到</title>
<style>body{font-family:sans-serif;display:flex;justify-content:center;align-items:center;height:100vh;margin:0;background:#0d1117;color:#f0f6fc;}
.container{text-align:center;}h1{font-size:72px;margin:0;color:#cf0a2c;}p{font-size:18px;color:#8b9496;}</style>
</head><body><div class="container"><h1>404</h1><p>演示页面未找到</p></div></body></html>
EOF

# Create a robots.txt
echo "User-agent: *
Disallow: /" > "$OUTDIR/robots.txt"

echo ""
echo "✅ 部署完成!"
echo "   目录: $(cd "$OUTDIR" && pwd)"
echo "   文件:"
ls -lh "$OUTDIR/" | tail -n +2 | awk '{print "       " $NF " (" $5 ")"}'
echo ""
echo "   部署到 gh-pages / Netlify / Vercel:"
echo "     cd $(cd "$OUTDIR" && pwd) && npx serve ."
echo ""

if [ "$SERVE" = true ]; then
  echo "🌐 启动预览服务器..."
  cd "$OUTDIR"
  PORT=8080
  if command -v python3 &>/dev/null; then
    python3 -m http.server "$PORT" &
    SERVER_PID=$!
  elif command -v npx &>/dev/null; then
    npx serve . -p "$PORT" -s &
    SERVER_PID=$!
  else
    echo "❌ 未找到可用的 HTTP 服务器 (需要 python3 或 npx)"
    exit 1
  fi
  URL="http://localhost:$PORT"
  echo "   $URL"
  if [ "$OPEN" = true ]; then
    open "$URL"
  fi
  echo "   Press Enter to stop..."
  read -r
  kill "$SERVER_PID" 2>/dev/null || true
fi
