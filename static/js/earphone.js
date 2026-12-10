// イヤホンモード（v1.17.30）: 相手の話を聞き取る → AI で訳す → 訳をイヤホンから声で流す、を止めるまで繰り返す。画面にも原文と訳を出す
// 自分の返事: 打った文を相手の言語に訳して、大きく表示（showBig）で見せる。声では流さない（イヤホンにつなぐと、音は全部イヤホンへ行くため）
// 1文ずつ: 訳して読み上げている間は聞いていないので、その間の相手の声は取りこぼす。声が続けて聞こえない・100回・15分・画面を離れる、で止まる
const EAR_KEY = 'tl_ear_v1';
const EAR_MAX_TURNS = 100, EAR_MAX_SILENT = 6, EAR_MAX_MS = 15 * 60 * 1000;

const Ear = (function () {
    let on = false, rec = null, silent = 0, turns = 0, lock = null, t0 = 0, ctx = [], ready = false, working = false;
    let pair = { from: convLangs.B, to: convLangs.A };
    try {
        const s = JSON.parse(localStorage.getItem(EAR_KEY) || 'null');
        if (s && langByName(s.from) && langByName(s.to)) pair = { from: s.from, to: s.to };
    } catch (e) {}
    const save = () => { try { localStorage.setItem(EAR_KEY, JSON.stringify(pair)); } catch (e) {} };
    const native = (n) => (langByName(n) || {}).native || n;

    function setState(st, text) {
        const s = $('ear-state'); s.dataset.state = st; s.textContent = text || '';
        const btn = $('ear-start'), live = st !== 'idle';
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        btn.classList.toggle('is-on', on);
        $('ear-start-t').textContent = on ? UI.ear_stop : UI.ear_start;
        btn.querySelector('i').className = on ? 'fa-solid fa-square' : 'fa-solid fa-microphone';
        $('ear-from').disabled = $('ear-to').disabled = $('ear-swap').disabled = on && live;
    }

    function init() {
        if (ready) return; ready = true;
        populateLangSelect($('ear-from'), pair.from);
        populateLangSelect($('ear-to'), pair.to);
        ['from', 'to'].forEach(k => $('ear-' + k).addEventListener('change', () => { pair[k] = $('ear-' + k).value; save(); check(); }));
    }
    function check() {
        const same = pair.from === pair.to;
        $('ear-warn').classList.toggle('hidden', !same);
        $('ear-start').disabled = same;
        return !same;
    }
    function swap() {
        const f = pair.from; pair.from = pair.to; pair.to = f;
        $('ear-from').value = pair.from; $('ear-to').value = pair.to; save(); check();
    }

    function open() {
        init();
        pair.from = langByName(pair.from) ? pair.from : convLangs.B;
        $('ear-from').value = pair.from; $('ear-to').value = pair.to;
        $('ear-panel').classList.remove('hidden');
        check(); setState('idle', UI.ear_idle);
        $('ear-src').textContent = ''; $('ear-out').textContent = ''; $('ear-pron').classList.add('hidden');
    }
    function stop(msg) {
        on = false; working = false;
        if (rec) { try { rec.stop(); } catch (e) {} rec = null; }
        try { if (hasTTS) speechSynthesis.cancel(); } catch (e) {}
        try { if (lock) lock.release(); } catch (e) {}
        lock = null;
        setState('idle', msg || UI.ear_idle);
    }
    function close() { stop(''); $('ear-panel').classList.add('hidden'); }

    function toggle() {
        unlockTTS();
        if (on) { stop(UI.ear_ended); return; }
        if (!check()) return;
        on = true; silent = 0; turns = 0; ctx = []; t0 = Date.now();
        try { if (navigator.wakeLock) navigator.wakeLock.request('screen').then(l => { lock = l; if (!on) l.release(); }).catch(() => {}); } catch (e) {}
        setState('listening', UI.ear_listening + ' (' + native(pair.from) + ')');   // 押した瞬間に、ボタンと表示を変える（マイクが動き出すまで待たない）
        listen();
    }
    const later = () => setTimeout(() => { if (on && !rec && !working) listen(); }, 350);

    function addLog(src, out) {
        const row = document.createElement('div'); row.className = 'ear-row';
        const a = document.createElement('div'); a.className = 'ear-row-s'; a.dir = 'auto'; a.textContent = src;
        const b = document.createElement('div'); b.className = 'ear-row-t'; b.dir = 'auto'; b.textContent = out;
        row.append(a, b);
        const log = $('ear-log'); log.prepend(row);
        while (log.children.length > 12) log.lastElementChild.remove();
    }

    async function handle(text) {
        working = true;
        $('ear-src').textContent = text; $('ear-out').textContent = '…'; $('ear-pron').classList.add('hidden');
        setState('translating', UI.ear_translating);
        try {
            const d = await convTranslate(text, pair.from, pair.to, ctx.slice(-4));
            if (!on) return false;
            $('ear-out').textContent = d.translation;
            const p = $('ear-pron'); p.textContent = d.pronunciation || ''; p.classList.toggle('hidden', !d.pronunciation);
            ctx.push({ speaker: 'A', text }); addLog(text, d.translation);
            addHistory({ mode: 'conversation', src: text, out: d.translation, srcLang: pair.from, tgt: pair.to, tcode: codeOf(pair.to) });
            if ($('ear-speak').checked) { setState('speaking', UI.ear_speaking); await speakAndWait(d.translation, codeOf(pair.to)); }
            return true;
        } catch (e) {
            if (on) stop(e instanceof TypeError ? UI.err_network : (e.message || UI.err_failed));
            return false;
        } finally {
            working = false;
            if (typeof refreshQuota === 'function') refreshQuota();
        }
    }

    function listen() {
        const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SR) { stop(UI.err_no_speech_api); return; }
        const r = new SR();
        r.lang = codeOf(pair.from); r.continuous = false; r.interimResults = true;
        let text = '', failed = '';
        r.onstart = () => setState('listening', UI.ear_listening + ' (' + native(pair.from) + ')');
        r.onresult = (ev) => {
            text = ''; for (let i = 0; i < ev.results.length; i++) text += ev.results[i][0].transcript;
            $('ear-src').textContent = text;
        };
        r.onerror = (ev) => { failed = ev.error || 'error'; };
        r.onend = async () => {
            rec = null;
            if (!on) return;
            if (['not-allowed', 'service-not-allowed', 'audio-capture'].includes(failed)) { stop(UI.ear_blocked); return; }
            if (failed === 'language-not-supported') { stop(UI.voice_lang_unsupported); return; }
            const t = text.trim();
            if (!t) { if (++silent >= EAR_MAX_SILENT) stop(UI.ear_silent); else later(); return; }
            silent = 0;
            const ok = await handle(t);
            if (!on || !ok) return;
            if (++turns >= EAR_MAX_TURNS || Date.now() - t0 > EAR_MAX_MS) stop(UI.ear_limit); else later();
        };
        rec = r;
        try { r.start(); } catch (e) { rec = null; stop(UI.ear_blocked); }
    }

    // 自分の返事: 相手の言語に訳して、大きく表示する（声では流さない）
    async function reply(ev) {
        ev.preventDefault();
        const inp = $('ear-reply'), text = inp.value.trim(), btn = $('ear-reply-btn');
        if (!text || btn.disabled) return false;
        btn.disabled = true;
        try {
            const d = await convTranslate(text, pair.to, pair.from, ctx.slice(-4));
            inp.value = '';
            addHistory({ mode: 'conversation', src: text, out: d.translation, srcLang: pair.to, tgt: pair.from, tcode: codeOf(pair.from) });
            showBig(d.translation, d.pronunciation || '', 'auto');
        } catch (e) {
            if (!on) setState('idle', e instanceof TypeError ? UI.err_network : (e.message || UI.err_failed));
            else $('ear-out').textContent = e instanceof TypeError ? UI.err_network : (e.message || UI.err_failed);
        } finally {
            btn.disabled = false;
            if (typeof refreshQuota === 'function') refreshQuota();
        }
        return false;
    }

    document.addEventListener('visibilitychange', () => { if (document.hidden && on) stop(UI.ear_bg); });
    return { open, close, toggle, swap, reply, get on() { return on; }, _stop: stop };
})();
