"""v1.16.3: LIMIT_PROFILE（free / paid_small / paid / paid_large）で上限をまとめて切り替える。個別の環境変数が優先。"""
import importlib

import pytest

ENVS = ("LIMIT_PROFILE", "RATE_PER_MIN", "DAILY_LIMIT_PER_IP", "SITE_RATE_PER_MIN", "SITE_DAILY_LIMIT", "QUOTA_SHOW_BELOW")


@pytest.fixture
def lim(monkeypatch):
    for k in ENVS:
        monkeypatch.delenv(k, raising=False)
    import limits
    limits._warned.clear()
    limits.limiter.reset()
    yield limits
    limits.limiter.reset()


def test_version():
    import app as appmod
    assert tuple(int(x) for x in appmod.APP_VERSION.split(".")) >= (1, 16, 3)


def test_free_is_identical_to_the_old_defaults(lim):
    st = lim.settings()
    assert (st["per_min"], st["per_ip"], st["site_min"], st["site_day"]) == (20, 300, 4, 3000)
    assert st["profile"] == "free" and st["quota_show_below"] == 500
    q = lim.limiter.quota()
    assert q["limit"] == 3000 and q["show"] is False


@pytest.mark.parametrize("name,expected", [
    ("paid_small", (20, 300, 60, 500)),
    ("paid", (20, 300, 60, 3000)),
    ("paid_large", (30, 500, 200, 10000)),
])
def test_paid_profiles(lim, monkeypatch, name, expected):
    monkeypatch.setenv("LIMIT_PROFILE", name)
    st = lim.settings()
    assert (st["per_min"], st["per_ip"], st["site_min"], st["site_day"]) == expected
    assert st["profile"] == name


def test_name_is_forgiving_and_unknown_falls_back_to_free_once(lim, monkeypatch, capsys):
    monkeypatch.setenv("LIMIT_PROFILE", " Paid-Small ")
    assert lim.settings()["profile"] == "paid_small"
    monkeypatch.setenv("LIMIT_PROFILE", "gold")
    assert lim.settings()["profile"] == "free" and lim.settings()["profile"] == "free"
    assert capsys.readouterr().out.count("unknown LIMIT_PROFILE 'gold'") == 1


def test_individual_env_vars_win_over_the_profile(lim, monkeypatch):
    monkeypatch.setenv("LIMIT_PROFILE", "paid")
    monkeypatch.setenv("SITE_DAILY_LIMIT", "16")
    monkeypatch.setenv("SITE_RATE_PER_MIN", "0")
    st = lim.settings()
    assert st["site_day"] == 16 and st["site_min"] == 0 and st["per_ip"] == 300
    monkeypatch.setenv("RATE_PER_MIN", "oops")          # 数字でない値は、プロファイルの値に戻る
    assert lim.settings()["per_min"] == 20


def test_check_uses_the_profile_values(lim, monkeypatch):
    # free: サイト全体は1分4回で err_busy。paid: 1分60回まで通る
    for i in range(4):
        assert lim.limiter.check(f"1.1.1.{i}") is None
    assert lim.limiter.check("1.1.1.9") == "err_busy"
    lim.limiter.reset()
    monkeypatch.setenv("LIMIT_PROFILE", "paid")
    assert all(lim.limiter.check(f"2.2.2.{i}") is None for i in range(30))
    # paid_small: 1日500回で err_daily（サイト全体）
    lim.limiter.reset()
    monkeypatch.setenv("LIMIT_PROFILE", "paid_small")
    monkeypatch.setenv("SITE_RATE_PER_MIN", "0")
    monkeypatch.setenv("RATE_PER_MIN", "100000")     # 1人の1分の上限は 0 で無効にはならないので、大きな値にする
    monkeypatch.setenv("DAILY_LIMIT_PER_IP", "100000")
    lim.limiter.site_day = 0
    for _ in range(500):
        assert lim.limiter.check("3.3.3.3") is None
    assert lim.limiter.check("3.3.3.3") == "err_daily"


def test_quota_follows_the_profile(lim, monkeypatch):
    monkeypatch.setenv("LIMIT_PROFILE", "paid_small")
    q = lim.limiter.quota()
    assert q["limit"] == 500 and q["show"] is True and q["remaining"] == 500   # 500 以下なので、画面に残り回数を出す
    monkeypatch.setenv("LIMIT_PROFILE", "paid")
    assert lim.limiter.quota()["show"] is False


def test_admin_stats_can_show_the_effective_limits(env, monkeypatch):
    app, *_ = env
    monkeypatch.setenv("ADMIN_TOKEN", "t0k")
    monkeypatch.setenv("LIMIT_PROFILE", "paid_large")
    for k in ("SITE_DAILY_LIMIT", "SITE_RATE_PER_MIN"):   # テスト用の環境が入れている個別の値を外す
        monkeypatch.delenv(k, raising=False)
    c = app.test_client()
    j = c.get("/api/stats?token=t0k&limits=1").get_json()
    assert j["profile"] == "paid_large" and j["site_day"] == 10000 and j["site_min"] == 200
    assert c.get("/api/stats?limits=1").status_code == 404                    # 合言葉なしは見えない


def test_docs_mention_the_profile():
    import os
    from conftest import ROOT
    r = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    assert "LIMIT_PROFILE" in r and "paid_small" in r
    y = open(os.path.join(ROOT, "render.yaml"), encoding="utf-8").read()
    assert "LIMIT_PROFILE" in y
