"""サーバーの「通信元」の確認（v1.17.9）。Gemini が「User location is not supported」と断ってきたとき、
どこと見られているか（IP・国）と、キーの確認用の軽い問い合わせ（モデル一覧。翻訳の枠は使わない）の結果を調べる。
キーそのものは、結果にも、ログにも出さない。"""
import json
import os
import urllib.error
import urllib.request

import gemini_client

TIMEOUT = 6
IP_URLS = ("https://ipinfo.io/json", "https://api.country.is")
PROBE_URL = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1"


def _get(url, headers=None, timeout=TIMEOUT):
    """(HTTPの状態, 本文) を返す。通信できないときは (0, エラー名)。テストで差し替える"""
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "tookie-egress/1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(20000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read(20000).decode("utf-8", "replace")
        except Exception:
            return e.code, ""
    except Exception as e:
        return 0, type(e).__name__


def _json(text):
    try:
        v = json.loads(text)
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def egress_info(key=None):
    """{ip, country, region, org, gemini_http, gemini_status, gemini_message} を返す（わからない項目は空）"""
    key = os.environ.get("GEMINI_API_KEY", "") if key is None else key
    out = {"ip": "", "country": "", "region": "", "org": "", "via": "direct", "gemini_http": None, "gemini_status": "", "gemini_message": ""}
    for url in IP_URLS:
        status, body = _get(url)
        d = _json(body) if status == 200 else {}
        if d.get("ip"):
            out.update(ip=str(d.get("ip", "")), country=str(d.get("country", "")), region=str(d.get("region", "")), org=str(d.get("org", "")))
            break
    if not key:
        out["gemini_status"] = "NO_KEY"
        return out
    out["via"] = "relay" if gemini_client.relay_enabled() else "direct"
    url = PROBE_URL if out["via"] == "direct" else gemini_client.base_url() + "/v1beta/models?pageSize=1"
    status, body = _get(url, {"x-goog-api-key": key.strip(), "User-Agent": "tookie-egress/1", **gemini_client.relay_headers()})
    out["gemini_http"] = status
    if status == 200:
        out["gemini_status"] = "OK"
    else:
        err = _json(body).get("error", {}) if status else {}
        out["gemini_status"] = str(err.get("status") or body[:40])
        msg = str(err.get("message", ""))
        out["gemini_message"] = msg.replace(key.strip(), "***")[:160]    # 念のため、キーが入っていても出さない
    return out


def summary_line(info):
    """起動ログ用の1行"""
    g = info.get("gemini_status") or "?"
    if info.get("gemini_http"):
        g += f" (HTTP {info['gemini_http']})"
    msg = f" {info['gemini_message']}" if info.get("gemini_message") else ""
    return (f"[startup] egress: ip={info.get('ip') or '?'} country={info.get('country') or '?'} region={info.get('region') or '?'} "
            f"org={info.get('org') or '?'} | gemini via={info.get('via') or 'direct'} models.list: {g}{msg}")
