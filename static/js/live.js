// ライブ表示（2/2）: 全画面のカメラで、映像の上に訳文を重ねたまま見せる。live_track.js の後に読み込む
// 流れ: 映像が止まる → その1コマを小さくして AI へ（/api/live-translate）→ 訳が返るまで前の訳を出したまま → 返ったら映像の上に重ねる。
// 訳したあとにカメラが動いても、動いた分だけ訳文をずらして追う（場面が変わったら隠す）。同じ場面では AI を呼び直さない。
// AI を呼ぶのは 3.5 秒に1回まで、2分で一度止めて「続ける」。数秒の遅れがあるので、動画のようになめらかには切り替わらない。
const Live = (function () {
    const cfg = { limitMs: 120000, minGap: 3500, tick: 350, steadyN: 2, steadyErr: 4, sameErr: 8, hideErr: 16, range: 12, side: 800, timeoutMs: 25000 };
    const $l = (id) => document.getElementById(id);
    let on = false, timer = null, t0 = 0, lastSend = 0, inflight = false, steady = 0, prev = null;
    let ref = null, shown = null, remaining = null, note = '', stopMsg = '', wake = null, ctl = null;
    const words = new Map();   // 原文 → 訳（同じ文字は前の訳のまま。言い回しがゆらがない）

    const fmt = (s, o) => String(s || '').replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
    const layer = () => $l('cam-live-layer');
    const video = () => $l('camera-video');

    function status() {
        const el = $l('cam-live-status');
        if (!el) return;
        let t;
        if (!on) t = stopMsg;   // 止まったあとに出しておく言葉（時間切れ・今日の分が尽きた）
        else if (inflight) t = UI.live_wait;
        else if (note) t = note;
        else {
            const left = Math.max(0, Math.ceil((cfg.limitMs - (Date.now() - t0)) / 1000));
            t = remaining == null ? fmt(UI.live_hold, {}) : fmt(UI.live_on, { t: left, n: remaining });
        }
        el.textContent = t;
        el.classList.toggle('hidden', !t);
    }

    // 映像の上に訳文を置く（映像は画面いっぱいに切り抜いて出しているので、その大きさ・位置に合わせた枠の中に置く）
    function place(blocks, vw, vh) {
        const lay = layer();
        if (!lay) return;
        lay.replaceChildren();
        if (!blocks || !blocks.length) return;
        const cw = lay.clientWidth, ch = lay.clientHeight, k = Math.max(cw / vw, ch / vh), dw = vw * k, dh = vh * k;
        const inner = document.createElement('div');
        inner.className = 'live-inner';
        inner.style.cssText = `left:${(cw - dw) / 2}px;top:${(ch - dh) / 2}px;width:${dw}px;height:${dh}px;`;
        lay.appendChild(inner);
        fillLayer(inner, blocks);
        fitLayer(inner);
    }

    function clearView() { shown = null; ref = null; const lay = layer(); if (lay) lay.replaceChildren(); }

    // カメラが動いた分、訳文をずらす。場面が変わったら隠す
    function follow(s) {
        const inner = layer() && layer().firstChild;
        if (!inner) return;
        if (s.err > cfg.hideErr) { inner.style.visibility = 'hidden'; return; }
        inner.style.visibility = '';
        const k = inner.clientWidth / ref.w;
        inner.style.transform = `translate(${s.dx * k}px, ${s.dy * k}px)`;
    }

    function frameDataUrl(v) {
        const k = Math.min(1, cfg.side / Math.max(v.videoWidth, v.videoHeight));
        const c = document.createElement('canvas');
        c.width = Math.max(1, Math.round(v.videoWidth * k));
        c.height = Math.max(1, Math.round(v.videoHeight * k));
        c.getContext('2d', { willReadFrequently: true }).drawImage(v, 0, 0, c.width, c.height);
        return { c, url: c.toDataURL('image/jpeg', 0.72) };
    }

    async function send(cur) {
        const v = video(), f = frameDataUrl(v), vw = v.videoWidth, vh = v.videoHeight;
        inflight = true; note = ''; lastSend = Date.now(); status();
        ctl = new AbortController();
        const to = setTimeout(() => ctl.abort(), cfg.timeoutMs);
        try {
            const fd = new FormData();
            fd.append('camera_data', f.url);
            const fm = document.querySelector('#camera-form [name=formality]');
            fd.append('formality', fm ? fm.value : 'auto');
            const r = await fetch('/api/live-translate', { method: 'POST', body: fd, signal: ctl.signal });
            const d = await r.json().catch(() => ({}));
            if (!on) return;
            if (!r.ok) { fail(d); return; }
            remaining = typeof d.remaining === 'number' ? d.remaining : remaining;
            const blocks = Array.isArray(d.blocks) ? d.blocks : [];
            if (blocks.length) { ovStylesFromCanvas(blocks, f.c); blocks.forEach(b => { const w = words.get(b.text); if (w) b.translation = w; else if (b.text) words.set(b.text, b.translation); }); }
            else note = UI.live_none;
            ref = cur; shown = { blocks, vw, vh };
            place(blocks, vw, vh);
        } catch (e) {
            if (on) { note = UI.err_connection || ''; lastSend = Date.now() + 5000; }
        } finally { clearTimeout(to); inflight = false; status(); }
    }

    // 上限や混雑のとき: 今日の分が尽きたら止める。回数の制限は少し待つ
    function fail(d) {
        note = d.error || '';
        if (d.key === 'err_daily' || d.key === 'err_no_key' || d.key === 'err_api_key') { stop(note); return; }
        lastSend = Date.now() + (d.key === 'err_rate' || d.key === 'err_busy' ? 12000 : 5000);
    }

    function tick() {
        if (!on) return;
        const cur = LiveTrack.thumb(video());
        if (!cur) return;
        if (Date.now() - t0 >= cfg.limitMs) { pause(); return; }
        steady = prev && LiveTrack.diff(prev, cur) < cfg.steadyErr ? steady + 1 : 0;
        prev = cur;
        let err = 255;
        if (ref) { const s = LiveTrack.shift(ref, cur, cfg.range); err = s.err; if (shown && shown.blocks.length) follow(s); }
        if (steady >= cfg.steadyN && (!ref || err > cfg.sameErr) && !inflight && Date.now() >= lastSend + cfg.minGap) send(cur);
        else status();
    }

    function ui(active) {
        const b = $l('cam-live'), box = $l('cam-full');
        if (b) b.setAttribute('aria-pressed', active ? 'true' : 'false');
        if (box) box.classList.toggle('cam-live', active);
    }
    const more = (show) => { const m = $l('cam-live-more'); if (m) m.classList.toggle('hidden', !show); };

    async function lock() { try { if (navigator.wakeLock) wake = await navigator.wakeLock.request('screen'); } catch (e) { wake = null; } }
    function unlock() { try { if (wake) wake.release(); } catch (e) { /* そのまま */ } wake = null; }

    function start() {
        if (on || !video() || !$l('cam-full') || $l('cam-full').classList.contains('hidden')) return;
        on = true; t0 = Date.now(); lastSend = 0; steady = 0; prev = null; note = ''; stopMsg = ''; words.clear(); clearView(); more(false); ui(true); lock(); status();
        timer = setInterval(tick, cfg.tick);
    }

    function stop(msg) {
        on = false; clearInterval(timer); timer = null; inflight = false; steady = 0; prev = null; note = ''; stopMsg = typeof msg === 'string' ? msg : '';
        if (ctl) { try { ctl.abort(); } catch (e) { /* そのまま */ } ctl = null; }
        clearView(); unlock(); ui(false); more(false); status();
    }

    // 時間が来たら止める（カメラは開いたまま）。「続ける」で、また始める
    function pause() { stop(UI.live_paused); more(true); }

    function toggle() { if (on) stop(); else start(); }

    document.addEventListener('visibilitychange', () => { if (document.hidden && on) stop(); });
    window.addEventListener('resize', () => { if (on && shown && shown.blocks.length) { place(shown.blocks, shown.vw, shown.vh); } });

    return { toggle, start, stop, resume: start, cfg, isOn: () => on, state: () => ({ on, inflight, shown, remaining, ref }) };
})();
