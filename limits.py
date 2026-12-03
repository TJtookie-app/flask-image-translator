"""利用制限（1分・1日・サイト全体の1分と1日）と簡易統計。すべてメモリ上（ワーカー1つ前提）。
再起動やデプロイで数え直しになるため、Google 側の上限（無料枠）より少し低めに設定しておく。

環境変数:
  LIMIT_PROFILE       上限のセットを 1 つで切り替える（v1.16.3）: free（既定。いままでの値）/ paid_small / paid / paid_large。
                      下の個別の環境変数を設定すると、そちらが優先される
  RATE_PER_MIN        IPごとの1分あたり上限（既定 20）
  DAILY_LIMIT_PER_IP  IPごとの1日あたり上限（既定 300）
  SITE_RATE_PER_MIN   サイト全体の1分あたり上限（既定 4。無料枠は1モデル1分5回。0で無効）
  SITE_DAILY_LIMIT    サイト全体の1日あたり上限（既定 3000。APIの無料枠・費用を守る）
  LIMIT_DAY_TZ        「1日」の区切りに使うタイムゾーン（既定 America/Los_Angeles。Gemini の無料枠は太平洋時間の0時に戻るため、合わせている）
  QUOTA_SHOW_BELOW    サイト全体の1日上限がこの値以下のときだけ、画面に「今日の残り回数」を出す（既定 500）
"""
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import os
import threading
import time


def _num(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


# 上限のセット（LIMIT_PROFILE）。free はこれまでの既定値と同じ（何も設定しなければ動作は変わらない）。
# 費用の目安は、軽いモデル（Gemini 3.1 Flash-Lite）で文章だけの概算: 1回 約0.0006 USD。写真は2倍強。
#   paid_small: 1日500回 → 月 約9 USD / paid: 1日3000回 → 月 約52 USD / paid_large: 1日10000回 → 月 約170 USD（上限いっぱいの場合）
PROFILES = {
    "free":       {"per_min": 20, "per_ip": 300, "site_min": 4,   "site_day": 3000},
    "paid_small": {"per_min": 20, "per_ip": 300, "site_min": 60,  "site_day": 500},
    "paid":       {"per_min": 20, "per_ip": 300, "site_min": 60,  "site_day": 3000},
    "paid_large": {"per_min": 30, "per_ip": 500, "site_min": 200, "site_day": 10000},
}
_ENV = {"per_min": "RATE_PER_MIN", "per_ip": "DAILY_LIMIT_PER_IP", "site_min": "SITE_RATE_PER_MIN", "site_day": "SITE_DAILY_LIMIT"}
_warned = set()


def profile_name():
    """LIMIT_PROFILE の名前（大文字小文字・ハイフンは見逃す）。知らない名前は free にして、ログに1回だけ出す"""
    raw = (os.environ.get("LIMIT_PROFILE") or "free").strip().lower().replace("-", "_")
    if raw in PROFILES:
        return raw
    if raw not in _warned:
        _warned.add(raw)
        print(f"[limits] unknown LIMIT_PROFILE '{raw}' -> using 'free'", flush=True)
    return "free"


def settings():
    """いま効いている上限。個別の環境変数があればそれを、なければ LIMIT_PROFILE の値を使う"""
    prof = PROFILES[profile_name()]
    out = {key: _num(env, prof[key]) for key, env in _ENV.items()}
    out["profile"] = profile_name()
    out["quota_show_below"] = _num("QUOTA_SHOW_BELOW", 500)
    return out


def _today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _limit_day(now=None):
    """利用制限の「1日」の区切り。Google の無料枠（太平洋時間の0時にリセット）に合わせる。
    タイムゾーンが読み込めないときは、太平洋標準時（UTC-8）で代用する"""
    now = now or datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        zone = ZoneInfo(os.environ.get("LIMIT_DAY_TZ") or "America/Los_Angeles")
    except Exception:
        zone = timezone(timedelta(hours=-8))
    return now.astimezone(zone).strftime("%Y-%m-%d")


class Limiter:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.hits = defaultdict(deque)   # ip -> 直近1分のタイムスタンプ
            self.day = _limit_day()
            self.per_ip_day = defaultdict(int)
            self.site_day = 0
            self.site_hits = deque()         # サイト全体の直近1分のタイムスタンプ

    def _roll(self):
        """日が変わっていたら、1日分の数え直しをする（lock を持った状態で呼ぶ）"""
        today = _limit_day()
        if today != self.day:
            self.day, self.per_ip_day, self.site_day = today, defaultdict(int), 0
            self.hits = defaultdict(deque)
            self.site_hits = deque()

    def quota(self, ip=None):
        """画面に出す「今日の残り回数」。サイト全体（みんなで共有）と、この端末（IP）ごとの2つ。
        remaining/limit/used は、サイト全体のもの（これまでと同じ）。you_* は、この端末のもの。
        show: サイトの上限が小さい（QUOTA_SHOW_BELOW 以下）か、どちらかの残りが少なくなったとき（上限の2割、最低10回）true。
        scope: 画面に出すほう（'site' か 'you'。残りが少ないほう）"""
        st = settings()
        limit, you_limit = st["site_day"], st["per_ip"]
        with self.lock:
            self._roll()
            used = self.site_day
            you_used = self.per_ip_day.get(ip, 0) if ip else 0
        remaining, you_remaining = max(0, limit - used), max(0, you_limit - you_used)
        site_small = limit <= st["quota_show_below"]
        low_site = remaining <= max(10, limit * 0.2)
        low_you = bool(ip) and you_remaining <= max(10, you_limit * 0.2)
        scope = "you" if low_you and (not (site_small or low_site) or you_remaining < remaining) else "site"
        return {"limit": limit, "used": used, "remaining": remaining,
                "you_limit": you_limit, "you_used": you_used, "you_remaining": you_remaining,
                "scope": scope, "show": site_small or low_site or low_you}

    def check(self, ip):
        """OKなら None。制限に当たったらエラーラベル名（err_rate / err_daily）を返し、OKなら1回分を消費する"""
        st = settings()
        per_min, per_ip, site, site_min = st["per_min"], st["per_ip"], st["site_day"], st["site_min"]
        now = time.time()
        with self.lock:
            self._roll()
            if self.site_day >= site or self.per_ip_day[ip] >= per_ip:
                return "err_daily"
            q = self.hits[ip]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= per_min:
                return "err_rate"
            sq = self.site_hits
            while sq and now - sq[0] > 60:
                sq.popleft()
            if site_min > 0 and len(sq) >= site_min:
                return "err_busy"
            sq.append(now)
            q.append(now)
            self.per_ip_day[ip] += 1
            self.site_day += 1
            return None


class Stats:
    """日別の件数（成功・エラー種別）。再起動で消える。ログにも出すので Render のログで追える"""
    KEEP_DAYS = 14

    def __init__(self):
        self.lock = threading.Lock()
        self.days = {}

    def reset(self):
        with self.lock:
            self.days = {}

    def record(self, kind, key="ok"):
        day = _today()
        with self.lock:
            d = self.days.setdefault(day, defaultdict(int))
            d["total"] += 1
            d[f"{kind}:{key}"] += 1
            for old in sorted(self.days)[:-self.KEEP_DAYS]:
                del self.days[old]
        if key != "ok":
            print(f"[stats] {kind} error: {key}", flush=True)

    def snapshot(self):
        with self.lock:
            return {day: dict(v) for day, v in sorted(self.days.items())}


limiter = Limiter()
stats = Stats()


def start_keepalive():
    """KEEP_ALIVE_URL が設定されていれば、10分ごとに自分の /healthz を叩いて Render の無料枠のスリープを防ぐ。
    ※外部の監視サービス（UptimeRobot等）で /healthz を5分おきに叩く方が確実"""
    url = os.environ.get("KEEP_ALIVE_URL")
    if not url:
        return

    def loop():
        import urllib.request
        while True:
            time.sleep(600)
            try:
                urllib.request.urlopen(url, timeout=15).read()
            except Exception as e:
                print(f"[keepalive] {e}", flush=True)

    threading.Thread(target=loop, daemon=True).start()
