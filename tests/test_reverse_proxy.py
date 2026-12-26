"""Regression coverage for the Core LAN boundary, with synthetic hosts and peers."""
import os
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from core.main import create_app
from core.proxy import trusted_proxy_ips


PUBLIC = "resoneth.example.test"
INTERNAL = "127.0.0.1:8080"
PROXY = "192.0.2.10"
CLIENT = "192.0.2.20"
HEALTH = "/api/v1/health"
PAIR = "/api/v1/players/pairing-code"


class ProxyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        web = self.root / "web"
        (web / "assets").mkdir(parents=True)
        (web / "index.html").write_text('<script src="/assets/app.js"></script>', encoding="utf-8")
        for name in ("app.js", "app.css", "icon.svg"):
            (web / "assets" / name).write_text("test", encoding="utf-8")
        env = patch.dict(os.environ, {
            "RESONETH_ALLOWED_HOSTS": f"{PUBLIC},{PUBLIC}:443,{PUBLIC}:8443,{INTERNAL},[::1]:8080",
            "RESONETH_TRUSTED_PROXY_IPS": PROXY,
            "RESONETH_ALLOWED_ORIGINS": "",
        })
        env.start()
        self.addCleanup(env.stop)
        self.app = create_app(self.root / "db.sqlite", self.root, web)

    def client(self, peer=CLIENT, app=None):
        return TestClient(app or self.app, base_url="http://" + INTERNAL, client=(peer, 50123))

    def proxied(self, scheme="https", host=PUBLIC, **extra):
        return {"Host": INTERNAL, "X-Forwarded-Proto": scheme, "X-Forwarded-Host": host,
                "Origin": scheme + "://" + host, **extra}

    def test_direct_and_proxy_http(self):
        with self.client() as c:
            for origin in (None, "http://" + INTERNAL):
                self.assertEqual(c.get(HEALTH, headers={"Origin": origin} if origin else {}).status_code, 200)
            self.assertEqual(c.post(PAIR, json={}, headers={"X-Resoneth": "1"}).status_code, 200)
        with self.client(PROXY) as c:
            self.assertEqual(c.get(HEALTH, headers=self.proxied("http")).status_code, 200)
            self.assertEqual(c.get(HEALTH, headers={"Host": PUBLIC, "X-Forwarded-Proto": "https",
                            "Origin": "https://" + PUBLIC}).status_code, 200)

    def test_https_gui_assets_read_write_and_redirect(self):
        with self.client(PROXY) as c:
            headers = self.proxied()
            for path in ("/", "/studio", "/assets/app.js", "/assets/app.css", "/assets/icon.svg", HEALTH):
                with self.subTest(path=path):
                    self.assertEqual(c.get(path, headers=headers).status_code, 200)
            self.assertEqual(c.post(PAIR, json={}, headers={**headers, "X-Resoneth": "1"}).status_code, 200)
            self.assertEqual(c.post(PAIR, json={}, headers=headers).status_code, 403)
            self.assertEqual(c.post(PAIR, content="x", headers={**headers, "X-Resoneth": "1"}).status_code, 415)
            result = c.get(HEALTH + "/", headers=headers, follow_redirects=False)
            self.assertEqual(result.status_code, 307)
            self.assertEqual(result.headers["location"], "https://" + PUBLIC + HEALTH)
            self.assertNotIn("access-control-allow-origin", c.get(HEALTH, headers=headers).headers)
            # External navigation Referer is not a trusted origin or proxy signal.
            self.assertEqual(c.get("/", headers={"Host": PUBLIC, "Referer": "https://other.invalid/"}).status_code, 200)

    def test_origin_scheme_host_port_mismatch_and_malformed(self):
        with self.client(PROXY) as c:
            for origin in ("http://" + PUBLIC, "https://other.invalid", "https://" + PUBLIC + ":8443",
                           "null", "", "https://" + PUBLIC + "/", "https://user@" + PUBLIC):
                with self.subTest(origin=origin):
                    result = c.get(HEALTH, headers={**self.proxied(), "Origin": origin})
                    self.assertEqual(result.status_code, 403)
            self.assertEqual(c.get(HEALTH, headers={**self.proxied(host=PUBLIC + ":443"),
                             "Origin": "https://" + PUBLIC}).status_code, 200)
            self.assertEqual(c.get(HEALTH, headers=self.proxied(host=PUBLIC + ":8443")).status_code, 200)
            self.assertEqual(c.get(HEALTH, headers=self.proxied(host="other.invalid")).status_code, 403)
            self.assertEqual(c.get(HEALTH, headers=list(self.proxied().items()) +
                             [("Origin", "https://other.invalid")]).status_code, 403)

    def test_untrusted_spoof_and_default_off(self):
        with self.client() as c:
            spoof = {**self.proxied(), "X-Forwarded-For": PROXY,
                     "Forwarded": f'for={PROXY};proto=https;host={PUBLIC}'}
            self.assertEqual(c.get(HEALTH, headers=spoof).status_code, 403)
            self.assertEqual(c.get(HEALTH, headers={**spoof, "Origin": "http://" + INTERNAL}).status_code, 200)
            self.assertEqual(c.get(HEALTH, headers={**spoof, "Host": "other.invalid",
                             "Origin": "http://other.invalid"}).status_code, 403)
        with patch.dict(os.environ, {"RESONETH_TRUSTED_PROXY_IPS": ""}):
            app = create_app(self.root / "db.sqlite", self.root)
        with self.client(PROXY, app) as c:
            self.assertEqual(c.get(HEALTH, headers=self.proxied()).status_code, 403)
            self.assertEqual(c.get(HEALTH).status_code, 200)
        with self.client(PROXY) as c:
            self.assertEqual(c.get(HEALTH, headers={"Host": PUBLIC,
                             "Forwarded": f'proto=https;host={PUBLIC}', "Origin": "https://" + PUBLIC}).status_code, 403)

    def test_invalid_or_duplicate_forwarded_values(self):
        with self.client(PROXY) as c:
            for key, values in (("X-Forwarded-Proto", ("https,http", "ftp", "", "HTTPS")),
                                ("X-Forwarded-Host", ("a,b", "user@host", "host/path", "host:99999", "host:0", ""))):
                for value in values:
                    with self.subTest(key=key, value=value):
                        self.assertEqual(c.get(HEALTH, headers=self.proxied(**{key: value})).status_code, 400)
                self.assertEqual(c.get(HEALTH, headers=list(self.proxied().items()) +
                                 [(key, self.proxied()[key])]).status_code, 400)
            self.assertEqual(c.get(HEALTH, headers=[("Host", INTERNAL), ("Host", PUBLIC)]).status_code, 400)

    def test_websocket_auth_and_origin(self):
        with self.client() as c:
            code = c.post(PAIR, json={}, headers={"X-Resoneth": "1"}).json()["code"]
            player = c.post("/api/v1/players/pair", json={"name": "Test", "code": code},
                            headers={"X-Resoneth": "1"}).json()
            path = "/ws/v1/players/" + player["id"]
            auth = {"Authorization": "Bearer " + player["token"], "Host": INTERNAL}
            with c.websocket_connect(path, headers=auth) as ws:
                self.assertEqual(ws.receive_json()["type"], "hello")
            with self.assertRaises(WebSocketDisconnect):
                with c.websocket_connect(path, headers={**auth, **self.proxied()}):
                    pass
        with self.client(PROXY) as c:
            with c.websocket_connect(path, headers={**auth, **self.proxied()}) as ws:
                self.assertEqual(ws.receive_json()["type"], "hello")
            with c.websocket_connect(path, headers={**auth, "X-Forwarded-Proto": "https",
                                 "X-Forwarded-Host": PUBLIC}) as ws:
                self.assertEqual(ws.receive_json()["type"], "hello")
            for headers in ({**auth, **self.proxied("http"), "Origin": "https://" + PUBLIC},
                            {**auth, **self.proxied(), "Origin": "https://other.invalid"},
                            {**auth, **self.proxied(), "Origin": "https://" + PUBLIC + ":8443"},
                            {**self.proxied(), "Authorization": "Bearer invalid"}):
                with self.assertRaises(WebSocketDisconnect):
                    with c.websocket_connect(path, headers=headers):
                        pass

    def test_shared_peer_explicit_origin(self):
        with patch.dict(os.environ, {"RESONETH_TRUSTED_PROXY_IPS": "",
                                     "RESONETH_ALLOWED_ORIGINS": "https://" + PUBLIC}):
            app = create_app(self.root / "shared.sqlite", self.root, self.root / "web")
        with self.client(CLIENT, app) as c:
            headers = {"Host": PUBLIC, "Origin": "https://" + PUBLIC}
            for path in ("/", "/assets/app.js", "/assets/app.css", HEALTH):
                self.assertEqual(c.get(path, headers=headers).status_code, 200)
            self.assertEqual(c.post(PAIR, json={}, headers={**headers, "X-Resoneth": "1"}).status_code, 200)
            self.assertEqual(c.post(PAIR, json={}, headers=headers).status_code, 403)
            for origin in ("https://other.invalid", "https://" + PUBLIC + ":8443", "null"):
                self.assertEqual(c.get(HEALTH, headers={**headers, "Origin": origin}).status_code, 403)
            self.assertEqual(c.get(HEALTH, headers=self.proxied()).status_code, 403)
            self.assertEqual(c.get(HEALTH, headers={**headers, "Host": PUBLIC + ":8443"}).status_code, 403)
            self.assertEqual(c.get(HEALTH, headers={"Origin": "http://" + INTERNAL}).status_code, 200)
            self.assertEqual(c.get(HEALTH, headers={**headers, "Origin": "http://" + PUBLIC}).status_code, 200)
            self.assertEqual(c.get(HEALTH, headers=list(headers.items()) + [("Origin", headers["Origin"])]).status_code, 403)
            self.assertNotIn("access-control-allow-origin", c.get(HEALTH, headers=headers).headers)
        with patch.dict(os.environ, {"RESONETH_ALLOWED_ORIGINS": "https://" + PUBLIC}):
            with self.assertRaises(ValueError):
                create_app(self.root / "invalid.sqlite", self.root)

    def test_server_preserves_raw_peer(self):
        # The production entry point must not let Uvicorn rewrite scheme/client
        # before the application trust check (including loopback/default trust).
        with patch("uvicorn.run") as run:
            runpy.run_module("core.__main__", run_name="__main__")
            self.assertIs(run.call_args.kwargs["proxy_headers"], False)

    def test_trust_config_only_literal_ips(self):
        self.assertEqual(len(trusted_proxy_ips(PROXY + ", ::1")), 2)
        for value in ("*", "0.0.0.0/0", "192.0.2.0/24", "localhost", PROXY + ",", "fe80::1%eth0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                trusted_proxy_ips(value)
