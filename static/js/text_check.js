// 文章チェック（v1.17.23）: 入力した文の誤字・不自然な言い回しを、同じ言語のまま直した案にして見せる（翻訳はしない）
// 「直して翻訳」で、直した文を入れてそのまま翻訳する。「直した文を入れる」は入れるだけ。押したときだけ AI を呼ぶ（1回）
(function () {
    const $ = (id) => document.getElementById(id);
    const ta = document.querySelector('#tab-text textarea[name=direct_text]');
    const openBtn = $('ck-open'), box = $('ck-box');
    if (!ta || !openBtn || !box) return;
    let busy = false, token = 0;

    const node = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
    const refresh = () => openBtn.classList.toggle('hidden', ta.value.trim().length < 2);
    const hide = () => { box.classList.add('hidden'); box.replaceChildren(); token++; };

    // 文字・単語ごとの差分（LCS）。直した所に印を付けるため。長すぎるときは印を付けない
    function marks(a, b) {
        const re = /\s+|[\p{L}\p{N}]+|[^\s\p{L}\p{N}]/gu;
        const x = a.match(re) || [], y = b.match(re) || [];
        if (x.length * y.length > 1500000) return [[b, false]];
        const w = y.length + 1, d = new Uint16Array((x.length + 1) * w);
        for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--)
            d[i * w + j] = x[i] === y[j] ? d[(i + 1) * w + j + 1] + 1 : Math.max(d[(i + 1) * w + j], d[i * w + j + 1]);
        const out = [];
        let i = 0, j = 0;
        const push = (t, ch) => { const l = out[out.length - 1]; if (l && l[1] === ch) l[0] += t; else out.push([t, ch]); };
        while (j < y.length) {
            if (i < x.length && x[i] === y[j]) { push(y[j], false); i++; j++; }
            else if (i < x.length && d[(i + 1) * w + j] >= d[i * w + j + 1]) i++;
            else { push(y[j], true); j++; }
        }
        return out;
    }

    function show(data, original) {
        box.replaceChildren(node('p', 'ck-h', UI.ck_title));
        if (!data.changed) {
            box.appendChild(node('p', 'ck-none', UI.ck_none));
            const c = node('button', 'ck-btn'); c.type = 'button'; c.textContent = UI.ck_close; c.addEventListener('click', hide);
            box.appendChild(c);
            return;
        }
        const out = node('div', 'ck-out'); out.dir = 'auto';
        marks(original, data.corrected).forEach(([t, ch]) => out.appendChild(ch ? node('mark', 'ck-mark', t) : document.createTextNode(t)));
        box.appendChild(out);
        if (data.notes && data.notes.length) {
            box.appendChild(node('p', 'ck-sub', UI.ck_notes));
            const ul = node('ul', 'ck-notes'); ul.dir = 'auto';
            data.notes.forEach(n => ul.appendChild(node('li', '', n)));
            box.appendChild(ul);
        }
        const row = node('div', 'ck-row');
        const use = (go) => {
            ta.value = data.corrected;
            ta.dispatchEvent(new Event('input', { bubbles: true }));
            hide();
            if (go && ta.form) ta.form.requestSubmit(); else ta.focus();
        };
        const run = node('button', 'ck-btn ck-main'); run.type = 'button'; run.textContent = UI.ck_run; run.addEventListener('click', () => use(true));
        const put = node('button', 'ck-btn'); put.type = 'button'; put.textContent = UI.ck_apply; put.addEventListener('click', () => use(false));
        const cl = node('button', 'ck-btn'); cl.type = 'button'; cl.textContent = UI.ck_close; cl.addEventListener('click', hide);
        row.append(run, put, cl);
        box.appendChild(row);
    }

    async function check() {
        const text = ta.value.trim();
        if (text.length < 2 || busy) return;
        busy = true; const mine = ++token; openBtn.disabled = true;
        box.classList.remove('hidden'); box.replaceChildren(node('p', 'ck-sub', UI.ck_loading));
        try {
            const r = await fetch('/api/check-text', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
            let data = {};
            try { data = await r.json(); } catch (e) {}
            if (!r.ok || typeof data.corrected !== 'string') throw new Error(data.error || UI.err_failed);
            if (mine === token) show(data, text);
        } catch (e) {
            if (mine === token) { box.replaceChildren(node('p', 'ck-err', e.message || UI.err_failed)); }
        } finally { busy = false; openBtn.disabled = false; }
    }

    openBtn.addEventListener('click', check);
    ta.addEventListener('input', () => { refresh(); if (!busy && !box.classList.contains('hidden')) hide(); });   // 入力を変えたら、前の案は消す
    window.addEventListener('pageshow', refresh);
    refresh();
})();
