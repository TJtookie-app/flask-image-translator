"""v1.16.4: 短い文の翻訳結果を、サーバーのメモリーに一時保管する（同じ文は Gemini を呼ばない）。"""
import json
import os

import pytest

from conftest import ROOT, start

BODY = {"text": "Where is the station?", "source": "English", "target": "Japanese"}


@pytest.fixture
def on(env):
    app, translator, calls, mp = env
    import tcache
    mp.setenv("TRANSLATE_CACHE_MAX", "50")
    mp.setenv("TRANSLATE_CACHE_TTL_SEC", "3600")
    mp.setenv("TRANSLATE_CACHE_MAX_CHARS", "200")
    tcache.cache.clear()
    c = app.test_client(); start(c, "Japanese")
    return c, calls, mp, tcache


def _post(c, **over):
    body = dict(BODY); body.update(over)
    return c.post("/api/translate-text", json=body)


def test_version_and_default_is_on_in_production_but_off_in_tests():
    import app as appmod
    import tcache
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 16, 4)
    assert tcache.settings()["max"] == 0                  # tests/conftest.py が 0 にしている
    os.environ.pop("TRANSLATE_CACHE_MAX", None)
    try:
        assert tcache.settings() == {"max": 500, "ttl": 86400, "max_chars": 200}      # 本番の既定
    finally:
        os.environ["TRANSLATE_CACHE_MAX"] = "0"


def test_second_identical_request_does_not_call_gemini_or_use_the_limit(on):
    c, calls, mp, tcache = on
    r1 = _post(c); r2 = _post(c)
    assert r1.status_code == r2.status_code == 200 and r1.get_json() == r2.get_json()
    assert len(calls) == 1
    from limits import limiter
    assert limiter.site_day == 1                           # 2回目は数えない
    info = tcache.cache.info()
    assert info["entries"] == 1 and info["hits"] == 1 and info["misses"] == 1


def test_hits_are_still_served_after_the_daily_limit_is_used_up(on):
    c, calls, mp, tcache = on
    mp.setenv("SITE_DAILY_LIMIT", "1")
    assert _post(c).status_code == 200
    assert _post(c, text="Another one").status_code != 200      # 上限に当たる
    assert _post(c).status_code == 200                          # 保管済みの文は、返せる
    assert len(calls) == 1


@pytest.mark.parametrize("over", [
    {"target": "French"}, {"source": "Auto"}, {"text": "Where is the station"},
    {"formality": "formal"}, {"pron": True}, {"glossary": [{"term": "station", "meaning": "駅"}]},
])
def test_anything_that_changes_the_answer_is_a_different_key(on, over):
    c, calls, mp, tcache = on
    _post(c); _post(c, **over)
    assert len(calls) == 2, over


def test_model_change_is_a_different_key(on):
    c, calls, mp, tcache = on
    import translator
    _post(c)
    mp.setattr(translator, "_model", lambda: "another-model")
    _post(c)
    assert len(calls) == 2


def test_context_and_long_texts_are_never_kept(on):
    c, calls, mp, tcache = on
    ctx = [{"speaker": "A", "text": "Hello"}]
    _post(c, context=ctx); _post(c, context=ctx)
    assert len(calls) == 2 and tcache.cache.info()["entries"] == 0
    long = "word " * 60                                          # 300文字
    _post(c, text=long); _post(c, text=long)
    assert len(calls) == 4 and tcache.cache.info()["entries"] == 0


def test_failures_and_empty_translations_are_not_kept(on):
    c, calls, mp, tcache = on
    import translator
    def boom(parts, system=None):
        raise RuntimeError("x")
    mp.setattr(translator, "_generate", boom)
    assert _post(c).status_code != 200
    assert tcache.cache.info()["entries"] == 0
    tcache.cache.put("k", {"translation": "  ", "source_text": "a"})
    assert tcache.cache.info()["entries"] == 0


def test_ttl_and_lru(on):
    c, calls, mp, tcache = on
    import time
    key = tcache.make_key("hi", "English", "Japanese", model="m")
    tcache.cache.put(key, {"translation": "やあ", "source_text": "hi"})
    assert tcache.cache.get(key)["translation"] == "やあ"
    real = time.time
    mp.setattr(time, "time", lambda: real() + 3601)
    assert tcache.cache.get(key) is None                         # 期限切れ
    mp.setattr(time, "time", real)
    mp.setenv("TRANSLATE_CACHE_MAX", "2")
    keys = [tcache.make_key("t%d" % i, "English", "Japanese", model="m") for i in range(3)]
    for k in keys:
        tcache.cache.put(k, {"translation": "x", "source_text": "t"})
    assert tcache.cache.get(keys[0]) is None and tcache.cache.get(keys[2]) is not None   # いちばん古いものから消える


def test_cache_returns_copies_and_keys_contain_no_text(on):
    c, calls, mp, tcache = on
    key = tcache.make_key("secret sentence", "English", "Japanese", model="m")
    assert "secret" not in key and len(key) == 64
    tcache.cache.put(key, {"translation": "a", "source_text": "b"})
    got = tcache.cache.get(key); got["translation"] = "changed"
    assert tcache.cache.get(key)["translation"] == "a"
    assert tcache.make_key("secret sentence", "English", "Japanese", model="m") == key     # 同じ起動の中では同じ鍵


def test_disabled_with_zero(on):
    c, calls, mp, tcache = on
    mp.setenv("TRANSLATE_CACHE_MAX", "0")
    _post(c); _post(c)
    assert len(calls) == 2


def test_admin_can_see_counts_but_not_contents(on):
    c, calls, mp, tcache = on
    mp.setenv("ADMIN_TOKEN", "t0k")
    _post(c); _post(c)
    j = c.get("/api/stats?token=t0k&cache=1").get_json()
    assert j["entries"] == 1 and j["hits"] == 1 and "station" not in json.dumps(j)
    assert c.get("/api/stats?cache=1").status_code == 404


def test_privacy_page_and_docs_explain_it(env):
    import labels_en
    import labels_ja
    for lab in (labels_ja.LABELS, labels_en.LABELS):
        assert lab["privacy_body_11"].strip()
    assert "最長24時間" in labels_ja.LABELS["privacy_body_11"] and "24 hours" in labels_en.LABELS["privacy_body_11"]
    app, *_ = env
    c = app.test_client(); start(c, "Japanese")
    assert "メモリー内に最長24時間" in c.get("/privacy").get_data(as_text=True)
    r = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    assert "TRANSLATE_CACHE_MAX" in r


def test_the_screen_form_route_uses_the_same_cache_for_text_and_voice(on):
    c, calls, mp, tcache = on
    from limits import limiter
    form = {"mode": "text", "direct_text": "Where is the station?", "source_lang": "English", "target_lang": "Japanese"}
    r1 = c.post("/", data=form); r2 = c.post("/", data=form)
    assert r1.status_code == r2.status_code == 200 and "Hello" in r2.get_data(as_text=True)
    assert len(calls) == 1 and limiter.site_day == 1
    v = {"mode": "voice", "voice_text": "Where is the station?", "source_lang": "English", "target_lang": "Japanese"}
    c.post("/", data=v)
    assert len(calls) == 1                                  # 音声の認識結果でも、同じ文なら使い回す
    # API 側と共有している（同じ鍵。画面のフォームは、言語を session から読む: 自動判定 → 日本語）
    from languages import AUTO
    assert _post(c, source=AUTO, target="Japanese").status_code == 200 and len(calls) == 1


def test_images_are_never_kept(on):
    c, calls, mp, tcache = on
    import io
    for _ in range(2):
        c.post("/", data={"mode": "image", "target_lang": "Japanese", "image": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 64), "a.png")})
    assert tcache.cache.info()["entries"] == 0
