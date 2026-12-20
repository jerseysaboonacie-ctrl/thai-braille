"""Test local speech routes and inspect stubbed Azure requests without networking."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import serve_classroom as app


class MemoryConnection:
    def __init__(self, raw):
        self.input = io.BytesIO(raw)
        self.output = io.BytesIO()

    def makefile(self, mode, *args):
        return self.input if mode == "rb" else self.output

    def settimeout(self, timeout):
        pass

    def sendall(self, data):
        self.output.write(data)


class SpeechServerTest(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {}, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def request(self, method="GET", path="/", body=None, host="localhost:8000",
                origin="http://localhost:8000", extra_headers=""):
        headers = f"Host: {host}\r\n"
        if method == "POST":
            if origin is not None:
                headers += f"Origin: {origin}\r\n"
            headers += f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n"
        request = f"{method} {path} HTTP/1.1\r\n{headers}{extra_headers}\r\n".encode()
        conn = MemoryConnection(request + (body or b""))
        app.ClassroomHandler(conn, ("127.0.0.1", 1), SimpleNamespace(server_port=8000))
        head, data = conn.output.getvalue().split(b"\r\n\r\n", 1)
        return int(head.split()[1]), head.lower(), data

    def speech(self, payload, **kwargs):
        return self.request("POST", "/api/speech", json.dumps(payload).encode(), **kwargs)

    def test_static_allowlist_head_and_query(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, "RELEASE", Path(folder)):
            for route, (filename, _) in app.STATIC.items():
                (Path(folder) / filename).write_bytes(b"fixture")
                self.assertEqual(self.request(path=route + "?x=1")[0::2], (200, b"fixture"))
                status, headers, body = self.request("HEAD", route)
                self.assertEqual((status, body), (200, b""))
                self.assertIn(b"content-length: 7", headers)
            for path in ("/.env", "/tests/", "/../index.html", "/%2e%2e/index.html"):
                self.assertEqual(self.request(path=path)[0], 404)
        self.assertEqual(self.request(host="example.org:8000")[0], 403)
        self.assertEqual(self.request(host="127.0.0.1:8000", path="/api/speech/status")[0], 200)

    def test_configuration_and_origin_checks(self):
        self.assertEqual(json.loads(self.request(path="/api/speech/status")[2]), {"configured": False})
        self.assertEqual(self.speech({"text": "สวัสดี"})[0], 503)
        for origin in (None, "null", "https://localhost:8000", "http://example.org:8000",
                       "http://127.0.0.1:8000"):
            self.assertEqual(self.speech({"text": "สวัสดี"}, origin=origin)[0], 403)
        os.environ.update(AZURE_SPEECH_KEY="dummy", AZURE_SPEECH_REGION="eastus/something")
        self.assertEqual(json.loads(self.request(path="/api/speech/status")[2]), {"configured": False})

    def test_validation(self):
        for payload in (["สวัสดี"], {"text": False}, {"text": ""}, {"text": "\u0000"}, {"text": "\ud800"}):
            self.assertEqual(self.speech(payload)[0], 400)
        self.assertEqual(self.speech({"text": "ก" * 2001})[0], 413)
        self.assertEqual(self.request("POST", "/api/speech", b"!" * (app.MAX_BODY + 1))[0], 413)
        self.assertEqual(self.request("POST", "/api/speech", b"{")[0], 400)
        self.assertEqual(self.request("POST", "/api/speech", b"{}", extra_headers="Transfer-Encoding: chunked\r\n")[0], 400)

    def test_azure_request_and_audio_response(self):
        os.environ.update(AZURE_SPEECH_KEY="dummy", AZURE_SPEECH_REGION="southeastasia")
        self.assertEqual(json.loads(self.request(path="/api/speech/status")[2]), {"configured": True})
        text = 'สวัสดี <voice name="x"> & ๑๒๓'
        with patch.object(app.http.client, "HTTPSConnection") as connect:
            connection = connect.return_value
            response = connection.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = b"ID3audio"
            status, headers, data = self.speech({"text": text})
        self.assertEqual((status, data), (200, b"ID3audio"))
        self.assertIn(b"content-type: audio/mpeg", headers)
        self.assertIn(b"cache-control: no-store", headers)
        self.assertNotIn(b"access-control", headers)
        connect.assert_called_once_with("southeastasia.tts.speech.microsoft.com", timeout=app.AZURE_TIMEOUT)
        args, kwargs = connection.request.call_args
        self.assertEqual(args, ("POST", "/cognitiveservices/v1"))
        self.assertEqual(kwargs["headers"]["Ocp-Apim-Subscription-Key"], "dummy")
        self.assertEqual(kwargs["headers"]["X-Microsoft-OutputFormat"], "audio-24khz-48kbitrate-mono-mp3")
        root = ET.fromstring(kwargs["body"])
        voice = root.find("{*}voice")
        self.assertEqual(voice.attrib["name"], "th-TH-PremwadeeNeural")
        prosody = voice.find("{*}prosody")
        self.assertEqual(prosody.attrib["rate"], "-5%")
        self.assertEqual(prosody.text, text)
        connection.close.assert_called_once()

    def test_upstream_redirect_and_failure_are_generic(self):
        os.environ.update(AZURE_SPEECH_KEY="dummy", AZURE_SPEECH_REGION="eastus")
        with patch.object(app.http.client, "HTTPSConnection") as connect:
            connection = connect.return_value
            response = connection.getresponse.return_value.__enter__.return_value
            response.status = 302
            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                status, headers, body = self.speech({"text": "private test"})
            self.assertEqual(status, 502)
            self.assertNotIn(b"private test", headers + body)
            self.assertEqual(stderr.getvalue(), "")
            connection.request.assert_called_once()
            response.read.assert_not_called()
            connection.request.side_effect = TimeoutError("secret upstream details")
            result = self.speech({"text": "private test"})
            self.assertEqual(result[0], 502)
            self.assertNotIn(b"secret", result[2])


if __name__ == "__main__":
    unittest.main()
