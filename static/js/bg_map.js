// 翻訳画面の背景の世界地図（v1.17.38）: 薄い地図を後ろに敷き、翻訳先の言語を変えると、その国へゆっくり動いて、国境線を光らせる。
// 赤いピンは出さない。地図は薄く（文字の読みやすさを変えない）。高コントラスト・「背景の地図」をオフにしたときは、出さない（ライト配色は、v1.17.47 から出す。濃い青に染める）（読み込みもしない）。
// 言語の選びは別の画面（/select-language）なので、前回の場所を sessionStorage に覚えておき、そこから動かす。位置情報は使わない。
(function () {
    const canvas = document.getElementById('bg-map'), dataEl = document.getElementById('bg-map-data');
    if (!canvas || !dataEl) return;
    const KEY = 'tl_bgmap_last', SCALE = 4.4;
    let entry = null, started = false;
    try { entry = JSON.parse(dataEl.textContent); } catch (e) {}
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const hidden = () => getComputedStyle(canvas).display === 'none';
    const last = () => { try { const v = JSON.parse(sessionStorage.getItem(KEY) || 'null'); return v && isFinite(v.lat) && isFinite(v.lon) ? v : null; } catch (e) { return null; } };
    const save = (lat, lon) => { try { sessionStorage.setItem(KEY, JSON.stringify({ lat, lon })); } catch (e) {} };

    const loadJs = (src) => new Promise((ok, ng) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = ng; document.head.appendChild(s); });
    function start() {                                  // 地図のコードも、ここで初めて読み込む（出さないときは、読み込まない。開いてすぐの操作を邪魔しない）
        if (started || hidden()) return;
        started = true;
        loadJs(dataEl.dataset.mapJs).then(() => loadJs(dataEl.dataset.countriesJs)).then(run).catch(() => { started = false; });
    }
    const isLight = () => document.documentElement.getAttribute('data-theme') === 'light';
    function paint() {                                  // 配色に合わせて、地図の濃さ・色を決める（ダーク: 薄い青い地図＋黄の国境線。ライト: 濃い青に染めた地図＋濃いオレンジ）
        const M = window.GeoMap; if (!M) return;
        if (isLight()) Object.assign(M.opts, { mapAlpha: 0.65, mapTint: 'rgba(20, 50, 100, .8)', hlFill: 0.3, hlStroke: 1, glow: 0, hl: '200, 90, 0' });
        else Object.assign(M.opts, { mapAlpha: 0.28, mapTint: '', hlFill: 0.1, hlStroke: 0.85, glow: 7, hl: '251, 191, 36' });
        M.redraw();
    }
    function run() {
        const M = window.GeoMap, C = window.GeoCountries;
        paint();
        canvas.dataset.src = dataEl.dataset.src;
        M.init(canvas, () => ({ x: 0.5, y: 0.5 }));
        const from = last() || (entry ? { lat: entry[0], lon: entry[1] } : { lat: 25, lon: 20 });
        M.setScale(SCALE, true); M.flyTo(from.lat, from.lon, true);
        C.load(dataEl.dataset.countries);
        if (entry) {
            C.setHighlight(entry[2].split(' ').filter(Boolean));
            M.flyTo(entry[0], entry[1], reduce || (from.lat === entry[0] && from.lon === entry[1]));   // 前回と違う言語のときだけ、動かす
            save(entry[0], entry[1]);
        }
    }
    // ページの表示を邪魔しないよう、読み込みが終わってから始める
    let armed = false;                                  // 読み込みが終わるまでは、設定の変更（起動時の適用も含む）では始めない
    const go = () => setTimeout(() => { armed = true; if (window.requestIdleCallback) requestIdleCallback(start, { timeout: 1500 }); else start(); }, 400);   // 開いてすぐの操作を邪魔しない
    if (document.readyState === 'complete') go(); else window.addEventListener('load', go);
    document.addEventListener('tl:settings', () => { if (armed && !started && !hidden()) start(); else if (started) paint(); });   // 設定で、あとから表示にしたとき
})();
