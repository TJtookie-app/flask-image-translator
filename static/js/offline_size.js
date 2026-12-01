// オフライン用に端末へ保存したデータの大きさを測る（v1.16.2）。ファイルの中身は読まず、保存されたファイルの大きさの記録を足す。
// 言語パック（翻訳モデル）: Cache API の 'transformers-cache'。翻訳エンジンと文字認識のデータ: 'tookie-omt'。
// 文字認識のデータは、Tesseract が IndexedDB（keyval-store）にも持つので、あればそれも足す。
// 記録が無いファイルだけ、中身を少しずつ読んで数える（メモリーを使わない）。
const OfflineSize = (function () {
    const MODEL_CACHE = 'transformers-cache', OMT_CACHE = 'tookie-omt';

    function fmt(bytes) {
        const mb = bytes / (1024 * 1024);
        if (mb >= 1024) return (mb / 1024).toFixed(1) + ' GB';
        return Math.max(1, Math.round(mb)) + ' MB';
    }

    async function sizeOf(res) {
        const n = parseInt(res.headers.get('content-length') || '', 10);
        if (n > 0) return n;
        try {
            const r = res.clone().body.getReader();
            let total = 0;
            for (;;) { const x = await r.read(); if (x.done) break; total += x.value.length; }
            return total;
        } catch (e) { return 0; }
    }

    // キャッシュの中の、URL ごとの大きさ: [[url, bytes], ...]
    async function entries(name) {
        if (!('caches' in window)) return [];
        try {
            if (!(await caches.keys()).includes(name)) return [];     // 無いキャッシュは、作らない
            const c = await caches.open(name), out = [];
            for (const req of await c.keys()) {
                const res = await c.match(req);
                out.push([req.url, res ? await sizeOf(res) : 0]);
            }
            return out;
        } catch (e) { return []; }
    }

    // Tesseract の保存（あれば）。無いデータベースを作ってしまわないよう、作られそうになったら中止する
    function idbBytes() {
        return new Promise((resolve) => {
            if (!window.indexedDB) return resolve(0);
            let req;
            try { req = indexedDB.open('keyval-store'); } catch (e) { return resolve(0); }
            req.onupgradeneeded = (e) => { try { e.target.transaction.abort(); } catch (x) { /* そのまま */ } };
            req.onerror = () => resolve(0);
            req.onsuccess = () => {
                const db = req.result;
                try {
                    if (!db.objectStoreNames.contains('keyval')) { db.close(); return resolve(0); }
                    let total = 0;
                    const cur = db.transaction('keyval', 'readonly').objectStore('keyval').openCursor();
                    cur.onsuccess = () => {
                        const c = cur.result;
                        if (!c) { db.close(); return resolve(total); }
                        const v = c.value;
                        total += (v && (v.byteLength || v.size || (v.buffer && v.buffer.byteLength))) || 0;
                        c.continue();
                    };
                    cur.onerror = () => { db.close(); resolve(total); };
                } catch (e) { try { db.close(); } catch (x) { /* そのまま */ } resolve(0); }
            };
        });
    }

    // → { models: {pair: bytes}, modelsTotal, ocr, engine, total }
    async function measure() {
        const out = { models: {}, modelsTotal: 0, ocr: 0, engine: 0, total: 0 };
        const ids = {};
        if (typeof OfflineMT !== 'undefined' && OfflineMT.PAIRS) OfflineMT.PAIRS.forEach(p => { ids[p] = OfflineMT.modelOf(p); });
        for (const [url, n] of await entries(MODEL_CACHE)) {
            out.modelsTotal += n;
            for (const p in ids) { if (ids[p] && url.includes('/' + ids[p] + '/')) { out.models[p] = (out.models[p] || 0) + n; break; } }
        }
        for (const [url, n] of await entries(OMT_CACHE)) {
            if (url.includes('/@tesseract.js-data/')) out.ocr += n; else out.engine += n;
        }
        out.ocr += await idbBytes();
        out.total = out.modelsTotal + out.ocr + out.engine;
        return out;
    }

    return { measure, fmt };
})();
