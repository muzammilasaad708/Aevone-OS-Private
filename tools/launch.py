"""Start the AEVONE OS static frontend only after localhost listener is ready."""
import functools
import json
from directory_engine import discover
import http.server
import sys
import subprocess
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'

class SafeHandler(http.server.SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path != '/api/directory/discover':
            self.send_error(404); return
        if self.headers.get('Host') not in ('localhost:4173','127.0.0.1:4173') or self.headers.get('Origin') not in ('http://localhost:4173','http://127.0.0.1:4173') or self.headers.get_content_type() != 'application/json':
            self.send_error(403); return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=8192: raise ValueError('Invalid request size')
            result={'rows':discover(json.loads(self.rfile.read(n)))}; status=200
        except ValueError as e: result={'error':str(e)}; status=400
        except Exception: result={'error':'OpenStreetMap temporarily unavailable or timed out. Retry later.'}; status=502
        body=json.dumps(result).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, fmt, *args):
        # No credentials logged, only the requested local static asset path.
        if not self.path.endswith('config.js'):
            print(fmt % args)

def main():
    if not (WEB/'config.js').exists():
        sys.exit('Public config.js is missing. Run CONFIGURE_AEVONE_OS.bat first.')
    # Verified CSC geography cache is persistent and prepared only when missing.
    # Failed external downloads never block the existing dashboard indefinitely.
    try:
        subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_csc_geography.py')],
                       timeout=40, check=False)
    except (OSError, subprocess.TimeoutExpired):
        print('CSC geography unavailable; manual-location fallback remains enabled.')
    handler = functools.partial(SafeHandler, directory=str(WEB))
    try:
        httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 4173), handler)
    except OSError as exc:
        sys.exit('Local port 4173 unavailable. Close the previous AEVONE OS instance and retry. '+str(exc))
    print('AEVONE OS ready: http://localhost:4173')
    print('Leave this window open while you use the app. Press Ctrl+C to stop.')
    webbrowser.open('http://localhost:4173/')
    try:
        httpd.serve_forever(poll_interval=.25)
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()

if __name__=='__main__': main()
