from datetime import timedelta
import os
import secrets

from flask import Flask

import hashlib

from limits import start_keepalive
from routes import register_routes

app = Flask(__name__)

_secret = os.environ.get("SECRET_KEY")
if not _secret:
    _secret = secrets.token_hex(32)
    print("[warn] SECRET_KEY が未設定です。再起動でセッションが無効になります。", flush=True)

app.secret_key = _secret
app.config.update(
    MAX_CONTENT_LENGTH=10 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=365),
    SESSION_COOKIE_SECURE=not os.environ.get("FLASK_DEBUG"),
)



def _asset_version():
    """static の中身から作る版番号。JS/CSSを更新したとき古いキャッシュを使わせない"""
    h = hashlib.md5()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
    for base, _dirs, files in sorted(os.walk(root)):
        for name in sorted(files):
            with open(os.path.join(base, name), "rb") as f:
                h.update(f.read())
    return h.hexdigest()[:8]


ASSET_V = _asset_version()
APP_VERSION = "1.17.15"   # 画面（設定の下）と X-App-Version ヘッダーに出る。どの版が動いているかの目印


@app.context_processor
def _inject_asset_version():
    return {"asset_v": ASSET_V, "app_version": APP_VERSION}


app.config["ASSET_V"] = ASSET_V


@app.after_request
def _security_headers(resp):
    """基本のセキュリティヘッダ。CSP は CDN（Tailwind/FontAwesome）を外す V13 で入れる"""
    h = resp.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "SAMEORIGIN")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("X-App-Version", APP_VERSION)
    if resp.mimetype == "text/html":   # ページ（HTML）は毎回サーバーに確認する。古いページと新しい CSS/JS が混ざらないように
        h.setdefault("Cache-Control", "no-cache")
    h.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=(self), payment=()")
    if not os.environ.get("FLASK_DEBUG"):
        h.setdefault("Strict-Transport-Security", "max-age=31536000")
    return resp

# ルートの登録
register_routes(app)
start_keepalive()


def _startup_note():
    """起動ログに版と主な部品の版を1行出す（Render のログで、実際に入っている google-genai の版を確認できる）"""
    from importlib import metadata
    parts = [f"TOOKIE V{APP_VERSION}"]
    for pkg in ("google-genai", "Flask", "gunicorn"):
        try:
            parts.append(f"{pkg} {metadata.version(pkg)}")
        except metadata.PackageNotFoundError:
            parts.append(f"{pkg} (なし)")
    print("[startup] " + " / ".join(parts), flush=True)
    from limits import settings as _limits
    st = _limits()
    print(f"[startup] limits: profile={st['profile']} per_min={st['per_min']} per_ip_day={st['per_ip']} "
          f"site_min={st['site_min']} site_day={st['site_day']}", flush=True)


_startup_note()


def _startup_egress():
    """起動のたびに、サーバーの通信元（IP・国）と Gemini の受け入れ状況を、別のスレッドで1回調べてログに出す（v1.17.9）。
    STARTUP_PROBE=0 で止められる。翻訳の枠は使わない（モデル一覧の取得だけ）"""
    if os.environ.get("STARTUP_PROBE", "1") == "0":
        return
    import threading

    def run():
        try:
            import egress
            print(egress.summary_line(egress.egress_info()), flush=True)
        except Exception as e:   # 調べものが失敗しても、サイトの起動には影響させない
            print(f"[startup] egress check failed: {type(e).__name__}", flush=True)
    threading.Thread(target=run, daemon=True).start()


_startup_egress()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=bool(os.environ.get("FLASK_DEBUG")))