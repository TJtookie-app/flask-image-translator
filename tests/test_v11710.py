"""v1.17.10: Gemini への中継（gemini_client.py / relay/）"""
import json, os, shutil, subprocess, sys, types
import pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import egress, gemini_client, translator

KEY = "AIzaSECRETSECRETSECRETSECRET12345"

@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("GEMINI_BASE_URL", raising=False)
    monkeypatch.delenv("GEMINI_RELAY_SECRET", raising=False)

def test_default_is_direct_and_unchanged():
    assert not gemini_client.relay_enabled()
    assert gemini_client.base_url() == gemini_client.GOOGLE_BASE
    assert gemini_client.http_options_kwargs(25) == {"timeout": 25000}
    assert gemini_client.relay_headers() == {}

def test_needs_both_url_and_secret_and_https(monkeypatch):
    monkeypatch.setenv("GEMINI_BASE_URL", "https://r.example.app/")
    assert not gemini_client.relay_enabled()                       # 合言葉がまだ
    monkeypatch.setenv("GEMINI_RELAY_SECRET", "abc")
    assert gemini_client.relay_enabled() and gemini_client.base_url() == "https://r.example.app"   # 末尾の / は取る
    kw = gemini_client.http_options_kwargs(40)
    assert kw == {"timeout": 40000, "base_url": "https://r.example.app", "headers": {"x-relay-secret": "abc"}}
    monkeypatch.setenv("GEMINI_BASE_URL", "http://evil.example.com")   # http は使わない（合言葉が平文で流れる）
    assert not gemini_client.relay_enabled() and gemini_client.http_options_kwargs(40) == {"timeout": 40000}
    monkeypatch.setenv("GEMINI_BASE_URL", "http://127.0.0.1:9")        # 試験用の手元だけは可
    assert gemini_client.relay_enabled()

def test_client_gets_relay_options(monkeypatch):
    seen = {}
    gg = sys.modules["google.genai"]; tt = sys.modules["google.genai.types"]
    monkeypatch.setattr(tt, "HttpOptions", lambda **kw: seen.setdefault("http", kw) or kw, raising=False)
    monkeypatch.setattr(gg, "Client", lambda **kw: seen.setdefault("client", kw) or kw, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setenv("GEMINI_BASE_URL", "https://r.example.app")
    monkeypatch.setenv("GEMINI_RELAY_SECRET", "abc")
    monkeypatch.setattr(translator, "_clients", {})
    translator._get_client(25)
    assert seen["http"]["base_url"] == "https://r.example.app" and seen["http"]["headers"]["x-relay-secret"] == "abc"
    assert seen["http"]["timeout"] == 25000 and seen["client"]["api_key"] == KEY

def test_egress_probe_goes_through_relay_and_reports_via(monkeypatch):
    calls = []
    def get(url, headers=None, timeout=6):
        calls.append((url, headers))
        if url.startswith("https://ipinfo.io"): return 200, json.dumps({"ip": "203.0.113.5", "country": "SG"})
        return 200, "{}"
    monkeypatch.setattr(egress, "_get", get)
    monkeypatch.setenv("GEMINI_BASE_URL", "https://r.example.app")
    monkeypatch.setenv("GEMINI_RELAY_SECRET", "abc")
    info = egress.egress_info(KEY)
    probe = calls[-1]
    assert probe[0] == "https://r.example.app/v1beta/models?pageSize=1"
    assert probe[1]["x-relay-secret"] == "abc" and probe[1]["x-goog-api-key"] == KEY
    line = egress.summary_line(info)
    assert "via=relay" in line and "OK" in line and KEY not in line and "abc" not in line

def test_egress_direct_unchanged(monkeypatch):
    calls = []
    monkeypatch.setattr(egress, "_get", lambda url, headers=None, timeout=6: (calls.append((url, headers)) or (200, "{}")))
    info = egress.egress_info(KEY)
    assert calls[-1][0] == egress.PROBE_URL and "x-relay-secret" not in calls[-1][1]
    assert "via=direct" in egress.summary_line(info)

@pytest.mark.skipif(not shutil.which("node"), reason="node がない")
def test_relay_function_with_fake_google():
    r = subprocess.run(["node", os.path.join(ROOT, "relay", "test_relay.js")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "relay ok" in r.stdout, r.stdout + r.stderr

def test_relay_files_and_region():
    cfg = json.load(open(os.path.join(ROOT, "relay", "vercel.json")))
    assert cfg["regions"] == ["iad1"] and cfg["rewrites"][0]["destination"] == "/api/relay"   # 米国東部（Google の対応地域）
    src = open(os.path.join(ROOT, "relay", "api", "relay.js"), encoding="utf-8").read()
    assert "x-relay-secret" in src and "RELAY_SECRET" in src and "timingSafeEqual" in src
    assert "console.log" not in src       # API キーを含みうるので、ログには出さない
