"""v1.17.9: サーバーの通信元の確認（egress.py）"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import egress

KEY = "AIzaSECRETSECRETSECRETSECRET12345"

def _fake(responses):
    calls = []
    def get(url, headers=None, timeout=6):
        calls.append((url, headers))
        for k, v in responses.items():
            if url.startswith(k): return v
        return 0, "ConnectionError"
    return get, calls

def test_location_not_supported_is_reported_without_the_key(monkeypatch):
    err = json.dumps({"error": {"code": 400, "message": "User location is not supported for the API use. key=" + KEY, "status": "FAILED_PRECONDITION"}})
    get, calls = _fake({"https://ipinfo.io": (200, json.dumps({"ip": "203.0.113.5", "country": "SG", "region": "Singapore", "org": "AS1 Example"})),
                        egress.PROBE_URL: (400, err)})
    monkeypatch.setattr(egress, "_get", get)
    info = egress.egress_info(KEY)
    assert info["ip"] == "203.0.113.5" and info["country"] == "SG"
    assert info["gemini_http"] == 400 and info["gemini_status"] == "FAILED_PRECONDITION"
    assert "location is not supported" in info["gemini_message"] and KEY not in json.dumps(info)
    line = egress.summary_line(info)
    assert "country=SG" in line and "FAILED_PRECONDITION" in line and "HTTP 400" in line and KEY not in line
    # キーは、ヘッダでだけ送る（URL には入れない）
    probe = [c for c in calls if c[0] == egress.PROBE_URL][0]
    assert KEY not in probe[0] and probe[1]["x-goog-api-key"] == KEY

def test_ok_and_fallback_ip_service(monkeypatch):
    get, _ = _fake({"https://ipinfo.io": (500, "x"), "https://api.country.is": (200, json.dumps({"ip": "198.51.100.7", "country": "US"})),
                    egress.PROBE_URL: (200, "{}")})
    monkeypatch.setattr(egress, "_get", get)
    info = egress.egress_info(KEY)
    assert info["country"] == "US" and info["gemini_status"] == "OK" and info["gemini_http"] == 200

def test_no_key_and_no_network(monkeypatch):
    monkeypatch.setattr(egress, "_get", lambda *a, **k: (0, "URLError"))
    info = egress.egress_info("")
    assert info["gemini_status"] == "NO_KEY" and info["ip"] == ""
    info = egress.egress_info(KEY)
    assert info["gemini_http"] == 0 and info["gemini_status"]
    assert "ip=?" in egress.summary_line(info)

def test_admin_endpoint_needs_token_and_hides_key(monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "t0k")
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setattr(egress, "_get", lambda url, headers=None, timeout=6: (200, json.dumps({"ip": "1.2.3.4", "country": "JP"})) if "ip" in url else (200, "{}"))
    from app import app
    c = app.test_client()
    assert c.get("/api/stats?egress=1").status_code == 404
    assert c.get("/api/stats?egress=1&token=wrong").status_code == 404
    r = c.get("/api/stats?egress=1&token=t0k")
    assert r.status_code == 200 and r.get_json()["country"] == "JP" and KEY not in r.get_data(as_text=True)

def test_startup_probe_is_off_in_tests_and_never_breaks_startup():
    assert os.environ.get("STARTUP_PROBE") == "0"
    src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
    assert "daemon=True" in src.split("def _startup_egress", 1)[1] and "except Exception" in src.split("def _startup_egress", 1)[1]
