// クイック翻訳（v1.17.21）: LINE などで文をコピー → ここで「貼り付けて翻訳」→「コピー」。キーボード翻訳の代わりになる、1つの画面。
// 翻訳元・翻訳先は、言語バーの設定をそのまま使う。「/?quick=1」で開くと、この画面から始まる（ホーム画面・ショートカットから開く用）。
// v1.17.24: テキストタブのボタンは消した（普通の翻訳と手間が変わらないため）。入口は /?quick=1 と QuickTranslate.open() だけ
// iPhone では、クリップボードは「貼り付け」を押したときにしか読めない（許可の「ペースト」が出る）。読めなければ、下の欄に貼り付ける。
const QuickTranslate = (function () {
    let el = null, inp, outBox, out, msg, copyBtn, prevFocus = null, busy = false;

    const langText = id => { const a = document.querySelector('#' + id + ' a'); return a ? a.textContent.trim() : ''; };
    const node = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
    const say = (t, bad) => { msg.textContent = t || ''; msg.classList.toggle('qt-bad', !!bad); };

    function build() {
        el = node('div', 'wl-overlay hidden');
        el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', UI.qt_title);
        const box = node('div', 'wl-box qt-box');
        const head = node('div', 'qt-head');
        head.appendChild(node('h2', 'wl-title', UI.qt_title));
        const x = node('button', 'qt-x'); x.type = 'button'; x.setAttribute('aria-label', UI.qt_close); x.innerHTML = '<i class="fa-solid fa-xmark"></i>';
        x.addEventListener('click', close); head.appendChild(x);
        const langs = node('p', 'qt-langs'); langs.id = 'qt-langs'; langs.dir = 'auto';
        const paste = node('button', 'qt-paste'); paste.type = 'button';
        paste.innerHTML = '<i class="fa-solid fa-paste"></i> '; paste.appendChild(node('span', '', UI.qt_paste));
        paste.addEventListener('click', pasteAndRun);
        inp = node('textarea', 'qt-in'); inp.rows = 3; inp.dir = 'auto'; inp.maxLength = 5000; inp.placeholder = UI.qt_in_ph;
        const run = node('button', 'qt-run'); run.type = 'button'; run.textContent = UI.qt_run;
        run.addEventListener('click', () => translate(inp.value));
        msg = node('p', 'qt-msg'); msg.setAttribute('role', 'status');
        outBox = node('div', 'qt-outbox hidden');
        out = node('div', 'qt-out'); out.dir = 'auto';
        copyBtn = node('button', 'qt-copy'); copyBtn.type = 'button';
        copyBtn.innerHTML = '<i class="fa-solid fa-copy"></i> '; copyBtn.appendChild(node('span', '', UI.qt_copy));
        copyBtn.addEventListener('click', copy);
        outBox.append(out, copyBtn);
        const sc = node('details', 'qt-sc');
        sc.appendChild(node('summary', '', UI.qt_sc_title));
        const ol = node('ol', 'qt-steps'); sc.appendChild(ol); sc.addEventListener('toggle', () => { if (sc.open && !ol.children.length) fillSteps(ol); });
        box.append(head, langs, paste, inp, run, msg, outBox, sc);
        el.appendChild(box);
        el.addEventListener('click', e => { if (e.target === el) close(); });
        document.addEventListener('keydown', e => { if (e.key === 'Escape' && !el.classList.contains('hidden')) close(); });
        document.body.appendChild(el);
    }

    function fillSteps(ol) {
        const url = location.origin + '/api/translate-text';
        String(UI.qt_sc_steps || '').split('\n').filter(Boolean).forEach(line => {
            ol.appendChild(node('li', '', line.replace('{url}', url).replace('{src}', typeof SOURCE_LANG !== 'undefined' ? SOURCE_LANG : 'Auto').replace('{tgt}', typeof TARGET_LANG !== 'undefined' ? TARGET_LANG : 'English')));
        });
    }

    async function translate(raw) {
        const text = String(raw || '').trim();
        if (!text || busy) { if (!text) say(UI.qt_empty, true); return; }
        busy = true; outBox.classList.add('hidden'); say(UI.loading_status || '…');
        try {
            const r = await fetch('/api/translate-text', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text, source: typeof SOURCE_LANG !== 'undefined' ? SOURCE_LANG : 'Auto', target: TARGET_LANG, pron: false }),
            });
            let data = {};
            try { data = await r.json(); } catch (e) {}
            if (!r.ok || !data.translation) throw new Error(data.error || UI.err_failed);
            out.textContent = data.translation; outBox.classList.remove('hidden'); say('');
            copyBtn.focus({ preventScroll: true });
        } catch (e) { say(e.message || UI.err_failed, true); }
        finally { busy = false; }
    }

    async function pasteAndRun() {
        let t = '';
        try { t = await navigator.clipboard.readText(); } catch (e) {}
        if (!String(t).trim()) { say(UI.qt_empty, true); inp.focus(); return; }
        inp.value = t; translate(t);
    }

    async function copy() {
        const t = out.textContent;
        let ok = false;
        try { await navigator.clipboard.writeText(t); ok = true; } catch (e) {}
        if (!ok) { try { const r = document.createRange(); r.selectNodeContents(out); const s = getSelection(); s.removeAllRanges(); s.addRange(r); ok = document.execCommand('copy'); } catch (e) {} }
        say(ok ? UI.qt_copied : UI.qt_copy_fail, !ok);
        if (ok && navigator.vibrate) { try { navigator.vibrate(12); } catch (e) {} }
    }

    function open() {
        if (!el) build();
        prevFocus = document.activeElement;
        document.getElementById('qt-langs').textContent = langText('source-lang-container') + ' → ' + langText('target-lang-container');
        el.classList.remove('hidden');
    }
    function close() { if (el) el.classList.add('hidden'); if (prevFocus && prevFocus.focus) { try { prevFocus.focus(); } catch (e) {} } }

    document.addEventListener('DOMContentLoaded', () => {
        const b = document.getElementById('qt-open');
        if (b) b.addEventListener('click', open);
        try {
            const u = new URL(location.href);
            if (u.searchParams.get('quick') === '1') { u.searchParams.delete('quick'); history.replaceState(null, '', u.pathname + u.search + u.hash); open(); }
        } catch (e) {}
    });
    return { open, close };
})();
