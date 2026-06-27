#!/usr/bin/env python3
"""
beautiful-ppt review — 本地预览服务器 + 实时刷新

用法:
  python3 review.py demo.html

启动一个 HTTP 服务器打开浏览器预览，修改 HTML 文件后自动刷新。
"""

import argparse
import http.server
import os
import socketserver
import subprocess
import sys
import threading
import time


def get_free_port():
    """Find a free port."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


def open_browser(url):
    """Open browser after a short delay."""
    def _open():
        time.sleep(0.5)
        try:
            subprocess.run(["open", url], check=False)
        except FileNotFoundError:
            pass
    threading.Thread(target=_open, daemon=True).start()


def create_livereload_script(port):
    """Generate the livereload script injection."""
    return f'''
<!-- beautiful-ppt livereload -->
<script>
(function() {{
  var ws = new WebSocket("ws://localhost:{port+1}/livereload");
  ws.onmessage = function(e) {{
    if (e.data === "reload") location.reload();
  }};
  ws.onclose = function() {{
    setTimeout(function() {{
      var ws2 = new WebSocket("ws://localhost:{port+1}/livereload");
      ws2.onmessage = function(e) {{ if (e.data === "reload") location.reload(); }};
    }}, 1000);
  }};
}})();
</script>
</body>'''


class PreviewHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP handler that injects livereload script."""

    def __init__(self, *args, **kwargs):
        self.livereload_script = kwargs.pop("livereload_script", "")
        super().__init__(*args, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def do_GET(self):
        if self.path == "/":
            self.path = "/index.html"
        # Serve the preview file
        super().do_GET()

        # Inject livereload for HTML files
        if self.path.endswith(".html") and self.livereload_script:
            # We can't modify after send, so let's handle differently
            pass


def start_watcher(directory, ws_port):
    """Watch for file changes and send reload signal via WebSocket."""
    import pathlib
    import asyncio
    import websockets

    connected = set()

    async def handler(websocket):
        connected.add(websocket)
        try:
            async for _ in websocket:
                pass
        except Exception:
            pass
        finally:
            connected.discard(websocket)

    async def broadcast_reload():
        if connected:
            await asyncio.gather(
                *[ws.send("reload") for ws in connected.copy()],
                return_exceptions=True
            )

    async def run_ws():
        server = await websockets.serve(handler, "localhost", ws_port, ping_interval=None)
        last_mtimes = {}
        while True:
            await asyncio.sleep(1.0)
            changed = False
            for f in pathlib.Path(directory).glob("**/*"):
                if f.is_file() and f.suffix in (".html", ".css", ".js", ".md"):
                    mtime = f.stat().st_mtime
                    if f"  {f}" not in last_mtimes:
                        last_mtimes[str(f)] = mtime
                    elif abs(last_mtimes[str(f)] - mtime) > 0.01:
                        if f.suffix in (".html", ".css"):
                            await broadcast_reload()
                        last_mtimes[str(f)] = mtime
                        changed = True
                        break
            if not changed:
                pass
        await server.wait_closed()

    t = threading.Thread(target=lambda: asyncio.run(run_ws()), daemon=True)
    t.start()


def main():
    parser = argparse.ArgumentParser(description="beautiful-ppt review — 本地预览服务器")
    parser.add_argument("file", nargs="?", default="index.html", help="HTML 文件路径 (默认: index.html)")
    parser.add_argument("-p", "--port", type=int, default=0, help="HTTP 端口 (默认: 自动分配)")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    parser.add_argument("--no-watch", action="store_true", help="禁用文件监控自动刷新")
    args = parser.parse_args()

    # Resolve file path
    file_path = os.path.abspath(args.file)
    if not os.path.exists(file_path):
        print(f"❌ 文件不存在: {args.file}")
        sys.exit(1)

    directory = os.path.dirname(file_path)
    base_name = os.path.basename(file_path)
    http_port = args.port or get_free_port()
    ws_port = http_port + 1

    # Inject livereload if watching — work on a temp copy, don't touch original
    if not args.no_watch:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        if "beautiful-ppt livereload" not in content:
            lr_script = f'''
<!-- beautiful-ppt livereload -->
<script>
(function() {{
  var ws = new WebSocket("ws://localhost:{ws_port}/livereload");
  ws.onmessage = function(e) {{ if (e.data === "reload") setTimeout(function(){{ location.reload(); }}, 100); }};
  ws.onclose = function() {{ setTimeout(function(){{ location.reload(); }}, 500); }};
}})();
</script>
</body>'''
            modified = content.replace("</body>", lr_script)
            # Write to a temp file, serve that instead
            temp_path = os.path.join(directory, f".preview_{base_name}")
            with open(temp_path, "w", encoding="utf-8") as f:
                f.write(modified)
            base_name = os.path.basename(temp_path)
            print("ℹ️  已创建预览副本（原始文件未修改）")

    # Start file watcher
    if not args.no_watch:
        watcher = threading.Thread(target=start_watcher, args=(directory, ws_port), daemon=True)
        watcher.start()

    # Start HTTP server
    os.chdir(directory)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Cache-Control", "no-cache")
            super().end_headers()

        def do_GET(self):
            if self.path == "/":
                self.path = "/" + base_name
            super().do_GET()

    server = socketserver.TCPServer(("", http_port), Handler)
    url = f"http://localhost:{http_port}"

    if not args.no_browser:
        open_browser(url)

    print(f"✅ Preview: {url}")
    print(f"   File: {file_path}")
    if not args.no_watch:
        print(f"   Auto-reload: 修改 {base_name} 后自动刷新")
    print("   Press Ctrl+C to stop")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 预览结束")
        server.shutdown()


if __name__ == "__main__":
    main()
