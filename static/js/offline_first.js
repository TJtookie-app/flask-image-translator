// オフライン優先（v1.16.5）: 「テキスト」の文を、できるだけ端末の中で訳す設定。
//  ・サーバーが使えない（混雑・上限・通信エラー）ときは、端末内の翻訳（簡易）に自動で切り替える    … ofFb（既定: OFF。OFF でも、エラーの下に「端末で訳す（簡易）」ボタンが出る）
//  ・前に訳した同じ文は、オンラインでもサーバーに送らず、覚えている訳を出す                       … ofMem（既定: OFF）
//  ・短い文（100文字まで）は、モデルが入っていれば先に端末で訳す                                 … ofShort（既定: OFF）
//  ・送信しないモード: 「テキスト」の文を一切サーバーに送らず、端末の中だけで訳す                 … ofPriv（既定: OFF）
// 圏外（navigator.onLine が false）のときの動きは、これまでどおり offline_text.js が受け持つ。
(function () {
    const $ = (id) => document.getElementById(id);
    const SHORT_MAX = 100;
    const FB_KEYS = ['err_busy', 'err_daily', 'err_rate', 'err_quota', 'err_overloaded', 'err_no_key', 'err_api_key', 'err_timeout', 'err_connection', 'err_failed'];
    let forceOnline = false;

    // ---- 設定のスイッチ（「オフライン」タブ）----
    [['set-of-fb', 'ofFb'], ['set-of-mem', 'ofMem'], ['set-of-short', 'ofShort'], ['set-of-priv', 'ofPriv']].forEach(([id, key]) => {
        const el = $(id);
        if (!el) return;
        el.checked = !!loadSettings()[key];
        el.addEventListener('change', () => { const s = loadSettings(); s[key] = el.checked; saveSettings(s); });
    });

    // 敬語・読み仮名・用語集を指定していない、ふつうの依頼か（指定があるときは、AI に任せる）
    function isPlain(form) {
        const v = (n) => { const e = form.elements[n]; return e ? String(e.value || '') : ''; };
        const g = v('glossary').trim();
        return (v('pron') || '0') === '0' && (v('formality') || 'auto') === 'auto' && (g === '' || g === '[]');
    }

    // 結果の欄に出す。note: 理由の一文
    function show(text, from, r, note, priv) {
        const card = $('local-result');
        card.querySelectorAll('.local-note').forEach((n) => n.remove());
        document.querySelectorAll('#tab-text .rc-box').forEach((b) => { if (b !== card) b.classList.add('hidden'); });
        $('local-msg').classList.add('hidden');
        $('local-out').textContent = r.out;
        const parts = [r.via === 'memory' ? UI.of_memory_hit : UI.of_basic];
        if (r.via !== 'memory') parts.push(OfflineText.viaText(r));
        if (note) parts.push(note);
        if (priv) parts.push(UI.of_priv_via);
        $('local-via').textContent = parts.filter(Boolean).join(' / ');
        const redo = $('local-redo');
        if (redo) redo.classList.toggle('hidden', !!priv || navigator.onLine === false);
        card.classList.remove('hidden');
        addHistory({ mode: 'text', src: text, out: r.out, srcLang: from, tgt: TARGET_LANG, tcode: codeOf(TARGET_LANG), pron: '', offline: true });
    }

    async function run(text) {
        const from = OfflineText.guess(text);
        let r;
        try { r = await OfflineText.translate(text, TARGET_LANG, from); } catch (e) { r = { error: 'failed' }; }
        return { from, r };
    }

    function sendOnline(form) {
        forceOnline = true;
        if (form.requestSubmit) form.requestSubmit(); else form.submit();
    }

    document.addEventListener('submit', (ev) => {
        const form = ev.target;
        if (!form || !form.closest || !form.closest('#tab-text') || !$('local-result') || navigator.onLine === false) return;
        if (forceOnline) { forceOnline = false; return; }
        const ta = form.querySelector('textarea');
        const text = (ta ? ta.value : '').trim();
        if (!text) return;
        const o = loadSettings(), plain = isPlain(form);
        const shortOk = o.ofShort && plain && text.length <= SHORT_MAX;
        if (!o.ofPriv && !shortOk) {
            // 前に訳した同じ文（ふつうの依頼のみ）
            const hit = o.ofMem && plain ? tmFind(text, TARGET_LANG, true) : null;
            if (!hit) return;
            ev.preventDefault(); ev.stopImmediatePropagation();
            show(text, OfflineText.guess(text), { out: hit.out, via: 'memory' }, '', false);
            return;
        }
        ev.preventDefault(); ev.stopImmediatePropagation();
        const btn = form.querySelector('button[type=submit]');
        if (btn) btn.disabled = true;
        run(text).then(({ from, r }) => {
            if (btn) btn.disabled = false;
            // 同じ文のメモリーは、設定がONなら使う。似ているだけの文は、短い文の先回しでは使わない（送信しないモードでは使う）
            if (!r.error && !(o.ofShort && !o.ofPriv && r.via === 'similar')) { show(text, from, r, '', o.ofPriv); return; }
            if (o.ofPriv) {
                const m = $('local-msg');
                m.textContent = (UI['lo_msg_' + r.error] || UI.lo_msg_failed) + OfflineText.missingText(r.missing) + ' ' + UI.of_priv_stop;
                m.classList.remove('hidden');
                $('local-result').classList.add('hidden');
                return;
            }
            sendOnline(form);          // 端末では訳せなかった: これまでどおりサーバーへ
        });
    }, true);

    // 「AIで訳し直す」
    const redo = $('local-redo');
    if (redo) redo.addEventListener('click', () => {
        const form = document.querySelector('#tab-text form');
        if (form) sendOnline(form);
    });

    // サーバーのエラー画面が出たとき（混雑・上限・通信エラー）。
    //  ・「自動で端末の訳に切り替える」が ON のとき: 端末で訳せるなら、そのまま訳して出す
    //  ・OFF（既定）のとき: エラーはそのまま見せ、下に「端末で訳す（簡易）」ボタンを出す（押したときだけ端末で訳す）
    const err = $('main-error');
    if (err && err.dataset.errorMode === 'text' && FB_KEYS.indexOf(err.dataset.errorKey) >= 0 && navigator.onLine !== false) {
        const ta = document.querySelector('#tab-text textarea');
        const text = (ta ? ta.value : '').trim();
        const apply = () => run(text).then(({ from, r }) => {
            if (r.error) return false;       // 訳せないときは、サーバーのエラーをそのまま見せる
            err.classList.add('hidden');
            const b = $('fb-btn'); if (b) b.remove();
            show(text, from, r, UI.of_fb_note, false);
            $('local-result').scrollIntoView({ block: 'nearest' });
            return true;
        });
        if (text && loadSettings().ofFb) apply();
        else if (text) {
            const btn = document.createElement('button');
            btn.type = 'button'; btn.id = 'fb-btn';
            btn.className = 'w-full mb-4 min-h-[2.75rem] text-sm text-indigo-200 border border-indigo-700 hover:bg-indigo-900/40 rounded-xl px-3 transition';
            btn.textContent = UI.of_fb_btn;
            btn.addEventListener('click', async () => {
                btn.disabled = true;
                const ok = await apply();
                btn.disabled = false;
                if (ok === false) { const r = await run(text); const m = $('local-msg'); m.textContent = (UI['lo_msg_' + r.r.error] || UI.lo_msg_failed) + OfflineText.missingText(r.r.missing); m.classList.remove('hidden'); }
            });
            err.insertAdjacentElement('afterend', btn);
        }
    }
})();
