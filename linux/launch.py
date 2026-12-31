#!/usr/bin/env python3
"""Launch the editor and its same-origin API connection on a loopback port."""
import argparse
import os
from tempfile import NamedTemporaryFile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
from pathlib import Path
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
import webbrowser

MAX_BODY = 12 * 1024 * 1024
MAX_RESPONSE = 2 * 1024 * 1024
FALLBACK_IDLE_SECONDS = 150
BROWSERS = ('chromium', 'chromium-browser', 'google-chrome', 'microsoft-edge', 'brave-browser')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def valid_api(url):
    if not isinstance(url, str) or len(url) > 2048 or re.search(r'[\x00-\x20\x7f\\]', url):
        return False
    try:
        parts = urlsplit(url)
        return (parts.scheme == 'https' and bool(parts.hostname) and parts.username is None
                and '#' not in url and parts.port != 0 and parts.path.endswith('/chat/completions'))
    except ValueError:
        return False


def status_message(status):
    if status in (401, 403):
        return '接口鉴权失败，请核对密钥和模型权限。'
    if status == 429:
        return '接口限流或额度不足，请检查服务商设置。'
    if status == 404:
        return '接口或模型未找到，请核对地址和模型名。'
    if status == 413:
        return '图像超出接口限制，请缩小照片。'
    if status in (400, 422):
        return '接口拒绝了请求，请确认模型支持图片输入。'
    if 500 <= status <= 599:
        return '服务商暂时不可用，请稍后重试。'
    return '接口请求未成功（HTTP {}）。'.format(status)


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, page):
        super().__init__(('127.0.0.1', 0), Handler)
        self.host = '127.0.0.1:{}'.format(self.server_port)
        self.origin = 'http://' + self.host
        self.token = secrets.token_urlsafe(32)
        html = page.read_text(encoding='utf-8-sig')
        head = '<meta name="help-bridge" content="{}">'.format(self.token)
        # Keep the default-browser fallback alive while the editor is open.
        head += ("<script>setInterval(()=>fetch('./index.html',{method:'HEAD',"
                 "headers:{'X-Help-Token':'" + self.token + "'}}).catch(()=>{}),25000)"
                 "</script>")
        if '<head>' not in html:
            self.server_close()
            raise ValueError('Missing head element in packaged index.html')
        self.html = html.replace('<head>', '<head>' + head, 1).encode('utf-8')
        self.last_seen = time.monotonic()
        self.vision_slot = threading.BoundedSemaphore(1)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(15)
        super().setup()

    def log_message(self, *_):
        # Incoming requests and upstream errors may contain user data.
        pass

    def matches(self, header, expected):
        return self.headers.get_all(header) == [expected]

    def local_host(self):
        return self.matches('Host', self.server.host)

    def valid_token(self):
        tokens = self.headers.get_all('X-Help-Token')
        return (tokens is not None and len(tokens) == 1 and len(tokens[0]) == len(self.server.token)
                and hmac.compare_digest(tokens[0].encode('utf-8'), self.server.token.encode('ascii')))

    def send_data(self, status, content, content_type, head=False):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Security-Policy',
                         "default-src 'none'; script-src 'unsafe-inline' 'wasm-unsafe-eval'; worker-src blob:; style-src 'unsafe-inline'; "
                         "img-src data: blob: 'self'; font-src data: blob: 'self'; connect-src 'self' data: blob:; media-src blob:; "
                         "frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        self.end_headers()
        if not head:
            try:
                self.wfile.write(content)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def error(self, status, message):
        body = json.dumps({'error': {'message': message}}, ensure_ascii=False).encode('utf-8')
        self.send_data(status, body, 'application/json; charset=utf-8')

    def handwriting(self, length=None):
        root = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local'/'share')/'helpu2write'
        bank = root/'handwriting.json'
        try:
            if length is None:
                data = bank.read_bytes() if bank.exists() else b'[]'
                self.send_data(200, data, 'application/json')
                return
            if length > 4000000:
                raise ValueError()
            data = self.rfile.read(length)
            rows = json.loads(data.decode('utf8'))
            if not isinstance(rows, list) or len(rows)>800:
                raise ValueError()
            for r in rows:
                if (not isinstance(r, dict) or set(r) != {'ch','png','lean','thick'}
                        or not re.fullmatch('[a-zA-Z0-9一-鿿]',r['ch'])
                        or not r['png'].startswith('data:image/png;base64,iVBOR')
                        or len(r['png'])>60000 or not -1<=r['lean']<=1 or not 0<=r['thick']<=2):
                    raise ValueError()
            if rows:
                root.mkdir(mode=0o700, parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=root,delete=False) as f:
                    temp = Path(f.name)
                    try:
                        f.write(data)
                        f.close()
                        temp.replace(bank)
                    finally:
                        temp.unlink(missing_ok=True)
            else:
                bank.unlink(missing_ok=True)
            self.send_data(200, b'{}', 'application/json')
        except (OSError, AttributeError, TypeError, ValueError, RecursionError):
            self.error(400, '本机笔迹读取或保存失败。')

    def do_GET(self):
        if self.path == '/handwriting':
            if not self.local_host() or not self.valid_token():
                return self.error(403, '本机会话无效。')
            return self.handwriting()
        if self.path != '/index.html':
            self.error(404, '找不到页面。')
            return
        if not self.local_host():
            self.error(403, '本机连接无效。')
            return
        self.server.last_seen = time.monotonic()
        self.send_data(200, self.server.html, 'text/html; charset=utf-8')

    def do_HEAD(self):
        if self.path != '/index.html' or not self.local_host() or not self.valid_token():
            self.send_data(403, b'', 'text/plain', head=True)
            return
        self.server.last_seen = time.monotonic()
        self.send_data(200, self.server.html, 'text/html; charset=utf-8', head=True)

    def do_POST(self):
        if self.path not in ('/vision','/handwriting'):
            self.error(404, '找不到接口。')
            return
        if not (self.local_host() and self.matches('Origin', self.server.origin) and self.valid_token()):
            self.error(403, '本机会话无效，请从应用重新打开页面。')
            return
        length = self.headers.get_all('Content-Length')
        if (self.headers.get_all('Transfer-Encoding') or length is None or len(length) != 1
                or not re.fullmatch(r'[0-9]{1,8}', length[0])):
            self.error(400, '请求长度无效。')
            return
        total = int(length[0])
        if not 0 < total <= MAX_BODY + 256 * 1024:
            self.error(413, '请求过大，请裁小或缩小照片。')
            return
        if self.headers.get_content_type() != 'application/json':
            self.error(415, '请选择 JSON 接口。')
            return
        if not self.server.vision_slot.acquire(blocking=False):
            self.error(409, '正在处理上一项请求，请稍候。')
            return
        try:
            self.server.last_seen = time.monotonic()
            if self.path == '/handwriting':
                return self.handwriting(total)
            self.forward(total)
        finally:
            self.server.last_seen = time.monotonic()
            self.server.vision_slot.release()

    def forward(self, length):
        try:
            message = json.loads(self.rfile.read(length).decode('utf-8'))
            url, key, body = (message[name] for name in ('url', 'key', 'body'))
            if not isinstance(body, str):
                raise ValueError()
            payload = body.encode('utf-8')
        except (KeyError, TypeError, ValueError, UnicodeError, socket.timeout, RecursionError):
            self.error(400, '请求内容无效。')
            return
        if not valid_api(url):
            self.error(400, '请输入 HTTPS 接口地址，路径须以 /chat/completions 结尾。')
            return
        if not isinstance(key, str) or not re.fullmatch(r'[!-~]{0,4096}', key):
            self.error(400, 'API 密钥格式无效。')
            return
        if not 0 < len(payload) <= MAX_BODY:
            self.error(413, '请求过大，请裁小或缩小照片。')
            return
        headers = {'Accept': 'application/json', 'Content-Type': 'application/json; charset=utf-8'}
        if key:
            headers['Authorization'] = 'Bearer ' + key
        try:
            # Direct HTTPS with the system trust store and an explicit no-redirect policy.
            with build_opener(ProxyHandler({}), NoRedirect()).open(
                    Request(url, data=payload, headers=headers, method='POST'), timeout=170) as response:
                content = response.read(MAX_RESPONSE + 1)
        except HTTPError as failure:
            status = failure.code
            failure.close()
            if 300 <= status < 400:
                self.error(502, '接口返回了重定向，请填写最终 HTTPS 地址。')
                return
            self.error(status if 400 <= status <= 599 else 502, status_message(status))
            return
        except (OSError, ValueError, UnicodeError, URLError) as failure:
            cause = getattr(failure, 'reason', failure)
            if isinstance(cause, ssl.SSLError):
                self.error(502, 'HTTPS 证书或连接验证失败，请核对域名。')
            elif isinstance(cause, socket.timeout):
                self.error(504, '接口响应超时，请检查网络或稍后重试。')
            else:
                self.error(502, '无法连接接口，请检查地址和网络。')
            return
        if len(content) > MAX_RESPONSE:
            self.error(502, '接口响应过大，请缩小识别范围后重试。')
            return
        self.send_data(200, content, 'application/json; charset=utf-8')


def launch(server, url):
    browser = next((path for name in BROWSERS if (path := shutil.which(name))), None)
    if browser:
        with TemporaryDirectory(prefix='helpu2write-') as profile:
            process = subprocess.Popen([browser, '--app=' + url, '--class=helpu2write',
                '--window-size=1240,850', '--user-data-dir=' + profile, '--no-first-run',
                '--disable-background-mode', '--disable-background-networking', '--disable-extensions'])
            try:
                process.wait()
            except KeyboardInterrupt:
                process.terminate()
                process.wait()
        return
    if not webbrowser.open(url):
        sys.exit('Could not open HelpU2Write. Install a modern web browser.')
    while time.monotonic() - server.last_seen < FALLBACK_IDLE_SECONDS:
        time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true', help='print the editor file URI and exit')
    group.add_argument('--serve', action='store_true', help='print a loopback URL without opening a browser')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    page = root / 'index.html'
    if not page.is_file():
        page = root.parent / 'share' / 'helpu2write' / 'index.html'
    if not page.is_file():
        sys.exit('Missing index.html. Restore the complete HelpU2Write package.')
    if args.check:
        print(page.as_uri())
        return
    with LocalServer(page) as server:
        url = server.origin + '/index.html'
        if args.serve:
            print(url, flush=True)
            server.serve_forever()
            return
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            launch(server, url)
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
