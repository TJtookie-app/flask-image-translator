"""Gemini への「宛先」の設定（v1.17.10）。
Google が Render の通信元を「User location is not supported」と断るとき、別の場所で動く中継（relay/）を経由して呼ぶ。
環境変数 GEMINI_BASE_URL（中継の URL。例 https://xxxx.vercel.app）と GEMINI_RELAY_SECRET（中継との合言葉）を両方入れたときだけ中継を使う。
どちらも空なら、これまでどおり Google へ直接つなぐ（挙動は変わらない）。AI 翻訳をほかのものに置き換えることはしない。"""
import os

GOOGLE_BASE = "https://generativelanguage.googleapis.com"


def relay_base_url():
    """中継の URL（末尾の / なし）。無効・未設定なら空文字。https のみ（試験用に localhost の http だけ可）"""
    url = os.environ.get("GEMINI_BASE_URL", "").strip().rstrip("/")
    if url.startswith("https://") or url.startswith("http://127.0.0.1") or url.startswith("http://localhost"):
        return url
    return ""


def relay_secret():
    return os.environ.get("GEMINI_RELAY_SECRET", "").strip()


def relay_enabled():
    """URL と合言葉がそろっているときだけ True"""
    return bool(relay_base_url() and relay_secret())


def base_url():
    return relay_base_url() if relay_enabled() else GOOGLE_BASE


def relay_headers():
    return {"x-relay-secret": relay_secret()} if relay_enabled() else {}


def http_options_kwargs(timeout_sec):
    """types.HttpOptions(**これ) に渡す引数。中継を使わないときは、待ち時間だけ"""
    kw = {"timeout": int(timeout_sec * 1000)}   # ミリ秒
    if relay_enabled():
        kw["base_url"] = relay_base_url()
        kw["headers"] = relay_headers()
    return kw
