"""短い文の翻訳結果の一時保管（v1.16.4）。同じ文がまた送られたとき、Gemini を呼ばずに前の結果を返す。

- サーバーのメモリー内だけ。ディスクには書かない。再起動・デプロイで消える。誰が送ったか（IP・端末）は結びつけない。
- 保管するのは、短い文（既定 200 文字まで）で、前の会話（context）が付いていないものだけ。長い文や会話の続きは保管しない。
- 鍵は、文・言語・用語集・敬語・読み方・モデル名を、起動ごとに変わる塩つきでハッシュにしたもの。
- 環境変数: TRANSLATE_CACHE_MAX（保管する件数。既定 500、0 で無効）、TRANSLATE_CACHE_TTL_SEC（保管する秒数。既定 86400）、
  TRANSLATE_CACHE_MAX_CHARS（対象の文字数。既定 200）
"""
from collections import OrderedDict
import hashlib
import json
import os
import secrets
import threading
import time

_SALT = secrets.token_bytes(16)


def _num(name, default):
    try:
        return max(0, int(os.environ.get(name, default)))
    except (TypeError, ValueError):
        return default


def settings():
    return {"max": _num("TRANSLATE_CACHE_MAX", 500), "ttl": _num("TRANSLATE_CACHE_TTL_SEC", 86400),
            "max_chars": _num("TRANSLATE_CACHE_MAX_CHARS", 200)}


def make_key(text, source, target, glossary=None, formality=None, pronunciation=False, model="", has_context=False):
    """保管の対象でなければ None（無効・長い文・会話の続き）"""
    st = settings()
    if st["max"] <= 0 or st["ttl"] <= 0 or has_context or not text or len(text) > st["max_chars"]:
        return None
    raw = json.dumps([text, source, target, glossary or [], formality or "", bool(pronunciation), model],
                     ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(_SALT + raw.encode("utf-8")).hexdigest()


class Cache:
    def __init__(self):
        self.lock = threading.Lock()
        self.items = OrderedDict()      # 鍵 -> (保管した時刻, 結果)
        self.hits = 0
        self.misses = 0

    def clear(self):
        with self.lock:
            self.items.clear()
            self.hits = self.misses = 0

    def get(self, key):
        if not key:
            return None
        ttl = settings()["ttl"]
        with self.lock:
            item = self.items.get(key)
            if item and time.time() - item[0] <= ttl:
                self.items.move_to_end(key)
                self.hits += 1
                return dict(item[1])
            if item:
                del self.items[key]
            self.misses += 1
            return None

    def put(self, key, result):
        if not key or not isinstance(result, dict) or not (result.get("translation") or "").strip():
            return
        cap = settings()["max"]
        with self.lock:
            self.items[key] = (time.time(), dict(result))
            self.items.move_to_end(key)
            while len(self.items) > cap:
                self.items.popitem(last=False)

    def info(self):
        with self.lock:
            return {"entries": len(self.items), "hits": self.hits, "misses": self.misses, **settings()}


cache = Cache()
