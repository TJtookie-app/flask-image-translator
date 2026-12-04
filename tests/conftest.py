import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("SECRET_KEY", "test")
os.environ.setdefault("SITE_RATE_PER_MIN", "0")   # ブラウザ確認でも、サイト全体の1分上限で止まらないように
os.environ.setdefault("TRANSLATE_CACHE_MAX", "0")   # 翻訳結果の一時保管（v1.16.4）は、確かめるテストだけが有効にする。ほかのテストは同じ文を何度も送るため
os.environ.setdefault("STARTUP_PROBE", "0")   # 起動時の通信元の確認（v1.17.9）は、テストでは外へ通信しない
os.environ["UI_LABELS_DIR"] = os.path.join(ROOT, "tests", "_labels")

# google-genai が無い環境でもテストできるよう、最小のダミーを用意（本物があればそれを使う）
try:
    import google.genai  # noqa: F401
except ImportError:
    g = types.ModuleType("google"); gg = types.ModuleType("google.genai")
    t = types.ModuleType("google.genai.types")
    t.Part = type("Part", (), {"from_bytes": staticmethod(lambda data, mime_type: ("img", mime_type))})
    gg.types = t; g.genai = gg
    sys.modules.update({"google": g, "google.genai": gg, "google.genai.types": t})

import pytest  # noqa: E402


@pytest.fixture()
def env(monkeypatch):
    import translator
    from limits import limiter, stats
    import ui_i18n
    from app import app
    app.config["TESTING"] = True
    import rates

    def no_network(url):   # テストが外のAPIへ取りに行かないように（必要なテストだけ差し替える）
        raise RuntimeError("no network in tests")
    rates.store.reset(); monkeypatch.setattr(rates, "_http_get", no_network)
    import tcache
    tcache.cache.clear()
    limiter.reset(); stats.reset(); ui_i18n._mem.clear(); ui_i18n._failed_at.clear()
    monkeypatch.setattr(translator, "RETRY_WAIT", 0)
    monkeypatch.setenv("SITE_RATE_PER_MIN", "0")   # サイト全体の1分上限は、個別のテストで必要なときだけ有効にする
    calls = []

    def fake(parts, system=None):
        calls.append((parts, system))
        return '{"detected_language":"Japanese","source_text":"こんにちは","translation":"Hello"}'
    monkeypatch.setattr(translator, "_generate", fake)
    return app, translator, calls, monkeypatch


def start(client, lang="Japanese"):
    return client.post("/set-display-language", data={"ui_lang": lang})
