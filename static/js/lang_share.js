// 国ごとの「使われる言語と割合」（v1.17.48）。データ: static/geo/lang_share.json（Unicode CLDR。tools/build_lang_share.py）。
// 割合は「その国の人口のうち、その言語を話せる人の割合」。2か国語を話す人がいるので、合計は100%を超えることがある。
//  ・start 画面と言語選びの画面の上に「いる国で使われる言語」（割合つき）を出す。国は、端末のタイムゾーン（なければ端末の言語の地域）から決める。位置情報は使わない
//  ・Globe で国をタップしたときの候補（下の帯）にも、割合を付ける（geo_explore.js が使う）
(function () {
    const dataEl = document.getElementById('geo-data');
    const url = dataEl && dataEl.dataset.share;
    if (!url) return;
    let data = null, loading = null;
    const load = () => loading || (loading = fetch(url).then((r) => (r.ok ? r.json() : null)).then((d) => { data = d; return d; }).catch(() => null));
    const flagOfCode = (cc) => (/^[A-Z]{2}$/.test(cc || '') ? String.fromCodePoint(0x1F1E6 + cc.charCodeAt(0) - 65, 0x1F1E6 + cc.charCodeAt(1) - 65) : '');
    const rows = (code) => (data && data[code]) || [];
    const pctOf = (code, name) => { const r = rows(code).find((x) => x[0] === name); return r ? r[1] : null; };
    const fmt = (p) => (p < 1 ? '<1' : String(p)) + '%';
    const T = (k, d) => (dataEl.dataset[k] || d);
    let dnLang = null, dnRegion = null;
    const LOC = dataEl.dataset.lsTitle ? [document.documentElement.lang || 'en'] : ['en'];   // 国・言語の名前の言語（言語選びの画面は、画面の言語。start 画面は English）
    const nameOfCode = (c) => { try { dnLang = dnLang || new Intl.DisplayNames(LOC, { type: 'language' }); return dnLang.of(c.replace('_', '-')) || c; } catch (e) { return c; } };
    const regionName = (c) => { try { dnRegion = dnRegion || new Intl.DisplayNames(LOC, { type: 'region' }); return dnRegion.of(c) || c; } catch (e) { return c; } };

    // 端末の国（タイムゾーン → 国。なければ、端末の言語の地域）。位置情報は使わない
    function detect() {
        const tzUrl = dataEl.dataset.tz;
        const fallback = () => { const t = String((navigator.languages || [navigator.language])[0] || '').split('-'); return t.length > 1 ? t[t.length - 1].toUpperCase() : ''; };
        let tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
        if (!tzUrl || !tz) return Promise.resolve(fallback());
        return fetch(tzUrl).then((r) => (r.ok ? r.json() : {})).catch(() => ({})).then((m) => m[tz] || fallback());
    }

    // 国の見出し＋割合の棒。app: { has(name), flag(name), native(name), make(name, inner) → 押せる要素 }
    function section(code, app) {
        const list = rows(code); if (!list.length) return null;
        const sec = document.createElement('section'); sec.className = 'region-group rec-group ls-group space-y-1';
        const h = document.createElement('h3'); h.className = 'text-xs font-semibold text-slate-400';
        h.textContent = flagOfCode(code) + ' ' + T('lsTitle', 'Languages spoken in {country}').replace('{country}', regionName(code));
        const box = document.createElement('div'); box.className = 'grid grid-cols-1 gap-1.5';
        list.forEach(([name, pct]) => {
            const ok = app.has(name);
            const inner = document.createElement('span'); inner.className = 'ls-in';
            const label = document.createElement('span'); label.className = 'ls-name';
            const nat = ok ? app.native(name) : '';
            label.textContent = ok ? (nat && nat !== name ? nat + ' · ' + name : name) : nameOfCode(name);
            const fl = ok ? app.flag(name) : '';
            if (fl) { const f = document.createElement('span'); f.className = 'fl'; f.setAttribute('aria-hidden', 'true'); f.textContent = fl; inner.appendChild(f); }
            const p = document.createElement('span'); p.className = 'ls-pct'; p.textContent = fmt(pct);
            const bar = document.createElement('span'); bar.className = 'ls-bar'; bar.style.setProperty('--w', Math.max(2, Math.min(100, pct)) + '%');
            inner.appendChild(label); inner.appendChild(p); inner.appendChild(bar);
            const el = ok ? app.make(name, inner) : inner;
            el.classList.add('ls-row'); if (!ok) el.classList.add('ls-off');
            box.appendChild(el);
        });
        const note = document.createElement('p'); note.className = 'ls-note'; note.textContent = T('lsNote', 'Share of people who speak it (can add up to over 100%)');
        sec.appendChild(h); sec.appendChild(box); sec.appendChild(note);
        return sec;
    }
    // start 画面: 国のおすすめの上に出す。押したときの動きは、Recommended の言語と同じ（二段階の選び方）
    function mountStart(grid, btnOf, nativeOf, flagOf) {
        return Promise.all([load(), detect()]).then(([d, code]) => {
            if (!d || !code || grid.querySelector('.ls-group')) return null;
            const sec = section(code, {
                has: (n) => !!btnOf(n), flag: (n) => flagOf(btnOf(n)), native: (n) => nativeOf(btnOf(n)),
                make: (n, inner) => { const b = document.createElement('button'); b.type = 'submit'; b.name = 'ui_lang'; b.value = n; b.className = 'rec-opt text-left rounded-xl border border-slate-800 bg-slate-950/60 hover:bg-indigo-950/40 transition min-w-0'; b.appendChild(inner); return b; },
            });
            if (sec) grid.insertBefore(sec, grid.firstChild);
            return sec;
        });
    }
    // 言語選びの画面: ふつうの言語と同じラジオ（name=target_lang）。そのまま選べる
    function mountPicker(scroll, form) {
        const radios = () => Array.from(form.querySelectorAll('input[name=target_lang]'));
        const find = (n) => radios().find((r) => r.value === n);
        const cur = () => { const r = radios().find((x) => x.checked); return r ? r.value : ''; };
        return Promise.all([load(), detect()]).then(([d, code]) => {
            if (!d || !code || scroll.querySelector('.ls-group')) return null;
            const sec = section(code, {
                has: (n) => !!find(n), flag: (n) => { const f = find(n).closest('label').querySelector('.fl'); return f ? f.textContent : ''; },
                native: (n) => { const s = find(n).closest('label').querySelector('span.block'); return s ? s.textContent.trim() : ''; },
                make: (n, inner) => {
                    const l = document.createElement('label'); l.className = 'lang-opt cursor-pointer rounded-xl bg-slate-950/60 hover:bg-indigo-950/40 border border-slate-800/80 p-2.5 transition';
                    const r = document.createElement('input'); r.type = 'radio'; r.name = 'target_lang'; r.value = n; r.className = 'sr-only'; r.checked = n === cur();
                    l.appendChild(r); l.appendChild(inner); return l;
                },
            });
            if (sec) { const first = scroll.querySelector('#recent-group') || scroll.querySelector('#all-group'); scroll.insertBefore(sec, first); }
            return sec;
        });
    }
    function merge(code, cands, has) {                           // 候補の並び: その国の言語（割合の多い順）→ほかの候補。最大8
        const out = [];
        rows(code).forEach((r) => { if (has(r[0]) && out.indexOf(r[0]) < 0) out.push(r[0]); });
        cands.forEach((n) => { if (out.indexOf(n) < 0) out.push(n); });
        return out.slice(0, 8);
    }
    const grid = document.getElementById('start-grid'), scroll = document.getElementById('lang-scroll'), pform = document.getElementById('lang-form');
    if (grid && window.GeoStart) { const S = window.GeoStart; mountStart(grid, S.btnOf, S.nativeOf, S.flagOf); }
    else if (scroll && pform) mountPicker(scroll, pform);
    // Globe の候補（チップ）に、割合を付ける
    function tag(chip, code, name) {
        const p = pctOf(code, name); if (p == null || chip.querySelector('.ls-chip-pct')) return;
        const e = document.createElement('span'); e.className = 'ls-chip-pct'; e.textContent = fmt(p); chip.appendChild(e);
    }
    window.LangShare = { merge, tag, load, rows, pctOf, fmt, detect, mountStart, mountPicker, regionName, nameOfCode, ready: () => !!data };
})();
