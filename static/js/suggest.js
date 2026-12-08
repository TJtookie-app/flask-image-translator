// 入力中の候補（v1.17.19）。履歴・翻訳メモリー・フレーズ集から、打った文字に近い文を出す（AI は呼ばない。端末の中だけで探す）。
// 前方一致 → 途中が一致 → 綴りが少し違う（もしかして）の順。押すと入力欄に入る（自動では訳さない）。
(function () {
    const MAX_SHOW = 3, MIN_LEN = 2, MAX_QUERY = 60, MAX_CAND = 120;
    const ta = document.querySelector('#tab-text textarea[name=direct_text]');
    const box = document.getElementById('sg-box');
    if (!ta || !box) return;
    const norm = s => String(s || '').normalize('NFKC').toLowerCase().replace(/[\s　.,!?;:'"()\[\]{}、。！？，．・「」『』…~〜\-_]+/g, '');
    let pb = null, timer = null;
    // 「Where is the station」→ [whereisthestation, isthestation, thestation, station]（途中の単語の頭からも探せるように）
    function wordTails(t) {
        const w = String(t).normalize('NFKC').toLowerCase().split(/\s+/).map(norm).filter(Boolean);
        return w.map((_, i) => w.slice(i).join('')).slice(1);
    }

    // 打ち間違いを許す距離（隣の文字の入れ替えは1回と数える。max を超えたら打ち切る）
    function lev(a, b, max) {
        if (Math.abs(a.length - b.length) > max) return max + 1;
        let pp = null, prev = Array.from({ length: b.length + 1 }, (_, j) => j);
        for (let i = 1; i <= a.length; i++) {
            const cur = [i]; let best = i;
            for (let j = 1; j <= b.length; j++) {
                let v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
                if (pp && i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, pp[j - 2] + 1);
                cur.push(v); if (v < best) best = v;
            }
            if (best > max) return max + 1;
            pp = prev; prev = cur;
        }
        return prev[b.length];
    }
    function limitOf(n) { return n < 3 ? 0 : (n <= 5 ? 1 : (n <= 10 ? 2 : 3)); }
    // 0=前方一致 1=途中の単語の頭から一致 2=綴り違い（距離つき）。合わなければ null。nc=空白・記号を除いた形、words=各単語の頭から
    function match(nq, c) {
        const nc = c.n;
        if (!nc || nc === nq) return null;
        if (nc.startsWith(nq)) return { rank: 0, d: 0 };
        if (nq.length >= 3 && (c.words.some(w => w.startsWith(nq)) || (/[^\x00-\x7f]/.test(nq) && nc.includes(nq)))) return { rank: 1, d: 0 };
        const lim = limitOf(nq.length);
        if (!lim) return null;
        let best = lim + 1;
        for (let n = Math.max(1, nq.length - lim); n <= nq.length + lim; n++) best = Math.min(best, lev(nq, nc.slice(0, n), lim));
        return best <= lim ? { rank: 2, d: best } : null;
    }

    async function loadPhrasebook() {
        if (pb) return pb;
        pb = { idx: null, files: {} };
        try {
            const get = async u => { const r = await fetch(u); if (!r.ok) throw 0; return r.json(); };
            pb.idx = await get('/static/phrasebook/index.json');
            const names = new Set([TARGET_LANG, SOURCE_LANG === AUTO_NAME ? UI_LANG : SOURCE_LANG, UI_LANG]);
            for (const n of names) {
                if (!PHRASE_LANGS.includes(n)) continue;
                try { pb.files[n] = await get('/static/phrasebook/' + codeOf(n).toLowerCase() + '.json'); } catch (e) {}
            }
        } catch (e) {}
        return pb;
    }

    // 候補を集める: { text, trans, kind: 'hist'|'phrase' }
    function candidates() {
        const list = [], seen = new Set();
        const add = (text, trans, kind) => {
            const t = String(text || '').trim(), k = norm(t);
            if (!t || !k || t.length > MAX_CAND || seen.has(k)) return;
            seen.add(k); list.push({ text: t, trans: String(trans || '').trim(), kind, n: k, words: wordTails(t) });
        };
        const srcOk = lang => !lang || SOURCE_LANG === AUTO_NAME || lang === SOURCE_LANG;
        try {
            loadHistory().forEach(e => {
                if (['text', 'voice', 'conversation'].indexOf(e.mode) < 0 || !e.src || !e.out) return;
                if (e.tgt === TARGET_LANG && srcOk(e.srcLang)) add(e.src, e.out, 'hist');                       // これまで訳した文
                else if (e.srcLang === TARGET_LANG && SOURCE_LANG === e.tgt) add(e.out, e.src, 'hist');         // 逆向きに使う（入れ替えたあと）
            });
            if (typeof tmLoad === 'function' && typeof tmEnabled === 'function' && tmEnabled()) {
                tmLoad().forEach(e => { if (e.t === TARGET_LANG && e.r && e.o) add(e.r, e.o, 'hist'); });
            }
        } catch (e) {}
        if (pb && pb.idx) {
            const mine = SOURCE_LANG === AUTO_NAME ? [UI_LANG, TARGET_LANG] : [SOURCE_LANG];
            mine.forEach(L => {
                const a = pb.files[L]; if (!a) return;
                const other = pb.files[L === TARGET_LANG ? (SOURCE_LANG === AUTO_NAME ? UI_LANG : SOURCE_LANG) : TARGET_LANG];
                pb.idx.forEach(cat => cat.phrases.forEach(p => { if (a[p.id]) add(a[p.id], other && other !== a ? other[p.id] : '', 'phrase'); }));
            });
        }
        return list;
    }

    function hide() { box.classList.add('hidden'); box.replaceChildren(); }
    function pick(text) {
        ta.value = text;
        ta.dispatchEvent(new Event('input', { bubbles: true }));
        hide(); ta.focus();
        try { ta.setSelectionRange(text.length, text.length); } catch (e) {}
    }
    function row(c) {
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'sg-row'; b.setAttribute('role', 'option');
        b.title = UI.sg_use || '';
        const ic = document.createElement('i');
        ic.className = 'sg-ic fa-solid ' + (c.rank === 2 ? 'fa-circle-question' : (c.kind === 'phrase' ? 'fa-book' : 'fa-clock-rotate-left'));
        ic.title = c.rank === 2 ? UI.sg_maybe : (c.kind === 'phrase' ? UI.sg_phrase : UI.sg_hist);
        const body = document.createElement('span'); body.className = 'sg-body';
        const t = document.createElement('span'); t.className = 'sg-text'; t.dir = 'auto'; t.textContent = c.text; body.appendChild(t);
        if (c.trans && c.trans !== c.text) { const s = document.createElement('span'); s.className = 'sg-sub'; s.dir = 'auto'; s.textContent = c.trans; body.appendChild(s); }
        const ar = document.createElement('span'); ar.className = 'sg-arrow'; ar.setAttribute('aria-hidden', 'true'); ar.textContent = '↖';
        b.append(ic, body, ar);
        b.addEventListener('click', () => pick(c.text));
        return b;
    }

    async function refresh() {
        const q = ta.value.trim(), nq = norm(q);
        if (nq.length < MIN_LEN || q.length > MAX_QUERY || document.activeElement !== ta) { hide(); return; }
        await loadPhrasebook();
        const hits = [];
        candidates().forEach(c => { const m = match(nq, c); if (m) hits.push(Object.assign(c, m)); });
        hits.sort((a, b) => a.rank - b.rank || a.d - b.d || (a.kind === b.kind ? 0 : (a.kind === 'hist' ? -1 : 1)) || a.text.length - b.text.length);
        if (ta.value.trim() !== q) return;     // 待っているあいだに打ち足された
        const top = hits.slice(0, MAX_SHOW);
        if (!top.length) { hide(); return; }
        box.replaceChildren(...top.map(row));
        box.classList.remove('hidden');
    }
    ta.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(refresh, 110); });
    ta.addEventListener('focus', () => { clearTimeout(timer); timer = setTimeout(refresh, 60); });
    ta.addEventListener('blur', () => setTimeout(hide, 180));
    box.addEventListener('pointerdown', e => e.preventDefault());      // 候補を押しても、入力欄のフォーカスを外さない
    ta.form && ta.form.addEventListener('submit', hide);
    window.TookieSuggest = { norm, lev, match };
})();
