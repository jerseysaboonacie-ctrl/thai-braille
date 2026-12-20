"""Serve the classroom app and optional Azure Speech on IPv4 loopback."""
import argparse
import http.client
import json
import os
from pathlib import Path
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape

RELEASE = Path(__file__).resolve().parent / "release"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
}
MAX_BODY = 32 * 1024
MAX_TEXT = 2000
MAX_AUDIO = 2 * 1024 * 1024
AZURE_TIMEOUT = 12
REGION = re.compile(r"[a-z][a-z0-9]{0,31}", re.ASCII)
INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def speech_config():
    key = os.environ.get("AZURE_SPEECH_KEY", "").strip()
    region = os.environ.get("AZURE_SPEECH_REGION", "").strip()
    if key and key.isascii() and key.isprintable() and REGION.fullmatch(region):
        return key, region
    return None


def synthesize(text, key, region):
    ssml = (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="th-TH">'
        '<voice name="th-TH-PremwadeeNeural"><prosody rate="-5%">'
        f"{escape(text)}</prosody></voice></speak>"
    )
    connection = http.client.HTTPSConnection(
        f"{region}.tts.speech.microsoft.com", timeout=AZURE_TIMEOUT
    )
    try:
        connection.request("POST", "/cognitiveservices/v1", body=ssml.encode("utf-8"), headers={
            "Content-Type": "application/ssml+xml; charset=utf-8",
            "Ocp-Apim-Subscription-Key": key,
            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            "User-Agent": "ThaiBrailleClassroom",
        })
        with connection.getresponse() as response:
            if response.status != 200:
                return None
            audio = response.read(MAX_AUDIO + 1)
            return audio if 0 < len(audio) <= MAX_AUDIO else None
    except (OSError, http.client.HTTPException, ValueError):
        return None
    finally:
        connection.close()


class ClassroomHandler(BaseHTTPRequestHandler):
    timeout = 5
    server_version = "ThaiBrailleClassroom"
    sys_version = ""

    def log_message(self, format, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.respond_json(code, {"error": "Request failed"})

    def respond(self, status, data, content_type):
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def respond_json(self, status, payload):
        self.respond(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

    def valid_host(self):
        hosts = self.headers.get_all("Host", [])
        port = self.server.server_port
        allowed = {f"localhost:{port}", f"127.0.0.1:{port}"}
        if port == 80:
            allowed.update(("localhost", "127.0.0.1"))
        return len(hosts) == 1 and hosts[0].lower() in allowed

    def do_GET(self):
        if not self.valid_host():
            self.send_error(403)
            return
        path = self.path.partition("?")[0]
        if path == "/api/speech/status":
            self.respond_json(200, {"configured": speech_config() is not None})
            return
        entry = STATIC.get(path)
        if not entry:
            self.send_error(404)
            return
        filename, content_type = entry
        try:
            data = (RELEASE / filename).read_bytes()
        except OSError:
            self.send_error(404)
            return
        self.respond(200, data, content_type)

    do_HEAD = do_GET

    def do_POST(self):
        if not self.valid_host() or self.headers.get_all("Origin", []) != [
            "http://" + self.headers["Host"].lower()
        ]:
            self.send_error(403)
            return
        if self.path.partition("?")[0] != "/api/speech":
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get_all("Transfer-Encoding") or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,9}", lengths[0]):
            self.send_error(400)
            return
        length = int(lengths[0])
        if length > MAX_BODY:
            self.send_error(413)
            return
        try:
            body = self.rfile.read(length)
            payload = json.loads(body.decode("utf-8")) if len(body) == length else None
            text = payload.get("text") if isinstance(payload, dict) else None
        except (UnicodeError, ValueError, RecursionError, OSError):
            text = None
        if not isinstance(text, str) or not text.strip() or INVALID_XML.search(text):
            self.send_error(400)
            return
        if len(text) > MAX_TEXT:
            self.send_error(413)
            return
        config = speech_config()
        if not config:
            self.respond_json(503, {"error": "Speech is not configured"})
            return
        audio = synthesize(text, *config)
        if audio is None:
            self.respond_json(502, {"error": "Speech service unavailable"})
            return
        self.respond(200, audio, "audio/mpeg")


class ClassroomServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # Avoid emitting request or upstream details on connection errors.
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    with ClassroomServer(("127.0.0.1", args.port), ClassroomHandler) as server:
        print(f"Thai Braille Studio: http://127.0.0.1:{args.port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
