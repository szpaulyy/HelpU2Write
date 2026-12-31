"""Opt-in static phone edition on a private IPv4 interface. No proxy, no POST."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import socket
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1] / 'mobile'
LAN = tuple(IPv4Network(n) for n in ['10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','127.0.0.0/8'])
TYPES = {
    'index.html':'text/html; charset=utf-8', 'app.js':'application/javascript; charset=utf-8',
    'ink.js':'application/javascript; charset=utf-8', 'style.css':'text/css; charset=utf-8',
    **{k+'.js':'application/javascript; charset=utf-8' for k in ('vision','scan-data','hand','scan','llama','draft','paper','pdf-runtime','faces','personal','layout','marks','anchors')},
    'paths.js':'application/javascript; charset=utf-8',
    'manifest.webmanifest':'application/manifest+json', 'sw.js':'application/javascript; charset=utf-8',
    'icon-192.png':'image/png', 'icon-512.png':'image/png',
}


def private(address):
    try:
        ip = IPv4Address(address)
    except ValueError:
        return False
    return any(ip in net for net in LAN)


def wifi_address():
    # Select the local route without sending any packets.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('192.0.2.1', 80))
            addr = sock.getsockname()[0]
            if private(addr):
                return addr
    except OSError:
        pass
    try:
        return next(ip for ip in socket.gethostbyname_ex(socket.gethostname())[2]
                    if private(ip) and not ip.startswith('127.'))
    except (StopIteration, OSError):
        return '127.0.0.1'


class Mobile(BaseHTTPRequestHandler):
    def do_GET(self):
        if not private(self.client_address[0]):
            return self.send_error(403)
        name = urlsplit(self.path).path.removeprefix('/') or 'index.html'
        if name not in TYPES:
            return self.send_error(404)
        file = ROOT/name
        if not file.is_file() or file.resolve().parent != ROOT.resolve() or file.is_symlink():
            return self.send_error(404)
        data = file.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', TYPES[name])
        self.send_header('Content-Length', str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cache-Control','no-cache')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; worker-src blob:; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self' https: data: blob:; font-src 'self' blob: data:; img-src 'self' data: blob:; "
                         "style-src 'self' 'unsafe-inline'; media-src blob:; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def show_qr(url):
    try:
        import cv2
        matrix = cv2.QRCodeEncoder_create().encode(url)
        for row in matrix:
            print(''.join('██' if cell else '  ' for cell in row))
    except (ImportError, AttributeError):
        pass


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default=wifi_address())
    parser.add_argument('--port', default=8782, type=int)
    opt=parser.parse_args()
    if not private(opt.host):
        parser.error('只支持本机或局域网 IPv4 地址')
    if not (ROOT/'index.html').is_file():
        parser.error('未找到 mobile/index.html')
    try:
        server=ThreadingHTTPServer((opt.host,opt.port),Mobile)
    except OSError as exc:
        sys.exit('启动失败，请确认本机地址和端口。'+str(exc))
    with server:
        url='http://%s:%d/' % server.server_address
        if opt.host.startswith('127.'):
            print('未选到局域网地址，请连接 Wi-Fi 后再启动。当前仅限本机预览。')
        print('帮你写手机轻量版 · 请只在可信的家庭 Wi-Fi 中使用。\n手机扫码或输入下列地址。')
        print(url)
        show_qr(url)
        print('只提供静态网页，照片留在手机。用完关闭此窗口。',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
