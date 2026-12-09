// つながり具合の表示と、自動の切り替え（v1.17.1）
//  状態: online（緑・Wi-Fi）／ offline（赤・飛行機）／ waking（黄・砂時計。つながっているのにサーバーが起きていない）
//  ・画面を見ている間、/healthz に軽く問い合わせる（ふだん45秒おき、失敗中は5秒おき）。ブラウザの online / offline の通知でもすぐ確かめる
//  ・通常の画面でオフラインと決まったら、3秒後にオフライン画面へ移る（キャンセルできる。入力中の文は引き継ぐ。移る直前にもう一度確かめる）
//  ・カメラが開いている／ライブ表示中／翻訳を送っている途中は、自動では移らない。表示は出して、「オフライン画面へ」を押したときだけ移る（v1.17.29）
//  ・サーバーが起きるのを待っている（黄色）だけでは、オフラインにしない。移るのは、端末が圏外、または通信がすぐ失敗するとき
//  ・オフライン画面でオンラインに戻ったら、「オンラインに戻りました」と、オンライン画面へのボタンを出す
const NetStatus = (function () {
    const $ = (id) => document.getElementById(id);
    const OFFLINE_PAGE = !!window.IS_OFFLINE_PAGE;
    const POLL_OK = 45000, POLL_FAIL = 5000, TIMEOUT = 4000, MOVE_MS = 3000, WAKE_MAX = 60, DRAFT_KEY = 'tl_draft_v1';
    const ICON = { online: 'fa-wifi', offline: 'fa-plane', waking: 'fa-hourglass-half' };
    let state = OFFLINE_PAGE ? 'offline' : 'online', fails = 0, timer = null, mover = null, toastTimer = null, canceled = false;

    // 1回の確認。'ok' | 'http'（サーバーが 5xx）| 'timeout' | 'error'（すぐ失敗）
    async function defaultProbe() {
        const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), TIMEOUT);
        try {
            const r = await fetch('/healthz', { cache: 'no-store', signal: ctl.signal });
            try { await r.text(); } catch (e) {}      // 中身まで読んで、通信を閉じる（読まないと、通信が続いているままになる）
            return r.ok ? 'ok' : 'http';
        } catch (e) { return e && e.name === 'AbortError' ? 'timeout' : 'error'; }
        finally { clearTimeout(t); }
    }
    let probe = defaultProbe;

    // ---- 作業中かどうか（作業中は自動で移らない）----
    let inflight = 0, submitUntil = 0;
    const _fetch = window.fetch ? window.fetch.bind(window) : null;
    if (_fetch) window.fetch = function (input, init) {          // 翻訳などの通信が続いている間を数える（この確認の通信は数えない）
        const url = typeof input === 'string' ? input : (input && input.url) || '';
        const p = _fetch(input, init);
        if (!/\/healthz/.test(url)) { inflight++; const done = () => { inflight = Math.max(0, inflight - 1); }; p.then(done, done); }
        return p;
    };
    document.addEventListener('submit', () => { submitUntil = Date.now() + 180000; }, true);   // 翻訳を送った（返ってくるまで）
    function busy() {
        const cam = $('cam-full');
        return inflight > 0 || Date.now() < submitUntil || !!(cam && !cam.classList.contains('hidden')) || (typeof Live !== 'undefined' && !!Live.isOn && !!Live.isOn());
    }

    function paint() {
        const pill = $('net-pill');
        if (!pill) return;
        pill.dataset.state = state;
        const i = pill.querySelector('i');
        if (i) i.className = 'fa-solid ' + ICON[state];
        const label = UI['net_' + state] || state;
        pill.setAttribute('aria-label', label); pill.title = label;
        const st = $('offline-status');
        if (st && OFFLINE_PAGE) {
            const ic = document.createElement('i');       // 文字の前の絵（飛行機など）は残す
            ic.className = 'fa-solid ' + (state === 'online' ? 'fa-circle-check' : ICON[state === 'waking' ? 'waking' : 'offline']);
            st.replaceChildren(ic, document.createTextNode(' ' + (state === 'online' ? UI.offline_back : (state === 'waking' ? UI.net_waking : UI.offline_title))));
            st.classList.toggle('text-emerald-300', state === 'online'); st.classList.toggle('text-amber-200', state !== 'online');
        }
    }

    function toast(msg, action, fn, ms) {
        const el = $('net-toast');
        if (!el) return;
        clearTimeout(toastTimer);
        el.replaceChildren();
        const p = document.createElement('span'); p.textContent = msg; el.appendChild(p);
        if (action) {
            const b = document.createElement('button');
            b.type = 'button'; b.className = 'net-toast-btn'; b.textContent = action; b.addEventListener('click', fn);
            el.appendChild(b);
        }
        el.classList.remove('hidden');
        if (ms) toastTimer = setTimeout(hideToast, ms);
    }
    function hideToast() { const el = $('net-toast'); if (el) el.classList.add('hidden'); }

    function saveDraft() {
        const ta = document.querySelector('#tab-text textarea');
        const v = ta ? ta.value.trim() : '';
        try { if (v) localStorage.setItem(DRAFT_KEY, JSON.stringify({ t: v.slice(0, 2000), ts: Date.now() })); } catch (e) {}
    }
    function loadDraft() {          // オフライン画面: 通常の画面で入れていた文を、入力欄に戻す（10分以内）
        try {
            const d = JSON.parse(localStorage.getItem(DRAFT_KEY) || 'null');
            localStorage.removeItem(DRAFT_KEY);
            const ta = $('omt-tab-in');
            if (d && d.t && Date.now() - d.ts < 600000 && ta && !ta.value) ta.value = d.t;
        } catch (e) {}
    }

    function cancelMove() { clearInterval(mover); mover = null; }
    async function hasOfflinePage() {
        try { return !!(window.caches && await caches.match('/offline', { ignoreSearch: true })); } catch (e) { return false; }
    }
    function goOffline() { cancelMove(); saveDraft(); location.assign('/offline'); }
    const manualToast = () => toast(UI.net_manual, UI.net_go_offline, goOffline, 10000);   // 作業中: 自動では移らず、押したときだけ移る（カメラの上にも出る。丸いマークを押しても、同じボタンが出る）

    // 移る直前にもう一度確かめる。つながっていれば移らない。作業中になっていたら、自動では移らない
    async function finishMove() {
        cancelMove();
        const kind = await probe();
        if (kind === 'ok') { fails = 0; setState('online'); return; }
        if (busy()) { manualToast(); return; }
        goOffline();
    }
    async function startMove() {
        if (OFFLINE_PAGE || canceled || mover) return;
        if (!(await hasOfflinePage())) { toast(UI.net_no_page, null, null, 6000); return; }
        if (busy()) { manualToast(); return; }
        let n = Math.round(MOVE_MS / 1000);
        const say = () => toast(UI.net_moving.replace('{n}', String(n)), UI.net_cancel, () => { canceled = true; cancelMove(); hideToast(); });
        say();
        mover = setInterval(() => {
            n -= 1;
            if (n <= 0) finishMove(); else say();
        }, 1000);
    }

    function setState(next) {
        if (next === state) return;
        const prev = state;
        state = next;
        paint();
        document.dispatchEvent(new CustomEvent('netstate', { detail: { state, prev } }));
        if (next === 'offline') startMove();
        if (next !== 'offline') { cancelMove(); if (!OFFLINE_PAGE) hideToast(); }
        if (next === 'waking' && !OFFLINE_PAGE) toast(UI.net_desc_waking, null, null, 8000);   // 起きるのを待っているだけ。移動はしない
        if (next === 'online') {
            canceled = false;
            if (OFFLINE_PAGE) {
                const go = document.querySelector('[onclick^="leaveOffline"]');
                if (go) { go.textContent = UI.net_back_go; go.classList.add('ring-2', 'ring-emerald-400'); }
                toast(UI.net_back_toast, UI.net_back_go, () => window.leaveOffline && window.leaveOffline(), 0);
            }
        }
    }

    async function check() {
        clearTimeout(timer);
        const kind = await probe();
        if (kind === 'ok') { fails = 0; setState('online'); }
        else {
            fails += (navigator.onLine === false ? 2 : 1);       // 端末が「圏外」と言っているときは、1回の失敗で決める
            if (fails >= 2) setState(navigator.onLine === false || kind === 'error' || fails >= WAKE_MAX ? 'offline' : 'waking');
        }
        schedule();
    }
    function schedule() {
        clearTimeout(timer);
        if (document.hidden) return;
        timer = setTimeout(check, state === 'online' && fails === 0 ? POLL_OK : POLL_FAIL);
    }

    function describe() {
        const go = state === 'offline' && !OFFLINE_PAGE;
        toast(UI['net_desc_' + state] || '', go ? UI.net_go_offline : null, go ? goOffline : null, go ? 7000 : 3500);
    }

    window.addEventListener('online', check);
    window.addEventListener('offline', check);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); else clearTimeout(timer); });
    document.addEventListener('DOMContentLoaded', () => {
        const pill = $('net-pill');
        if (pill) pill.addEventListener('click', describe);
        paint();
        if (OFFLINE_PAGE) loadDraft();
        check();
    });

    return { get state() { return state; }, busy, check, setProbe(f) { probe = f; }, _reset() { fails = 0; canceled = false; cancelMove(); } };
})();
window.NetStatus = NetStatus;   // pwa.js が、あるかどうかを見る
