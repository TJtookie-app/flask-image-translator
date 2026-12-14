// start 画面の背景エフェクトと「おすすめ」（v1.17.33）。位置情報は使わない（端末の言語設定とタイムゾーンだけで、端末の中で決める）。
//  ・言語を選ぶと（タップ）、背景の地図がその場所へ動き、旗が立ってから、いつもどおり決定する
//  ・リストをスクロール／検索すると、地図も、その言語の場所へゆっくり動く
//  ・上に「Recommended」（言語設定とタイムゾーンから、よく使われそうな言語を最大4つ）を出す。下の全言語は、これまでどおり選べる
(function () {
    const dataEl = document.getElementById('geo-data');
    const grid = document.getElementById('start-grid');
    const form = document.getElementById('start-form');
    const canvas = document.getElementById('geo-bg');
    const pin = document.getElementById('geo-pin');
    if (!dataEl || !grid || !form || !canvas || !pin || !window.GeoMap) return;
    let GEO = {};
    try { GEO = JSON.parse(dataEl.textContent); } catch (e) { return; }

    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const names = Object.keys(GEO);
    const byCode = {}, byPrimary = {};
    names.forEach((n) => {
        const c = GEO[n][3].toLowerCase();
        byCode[c] = n;
        const p = c.split('-')[0];
        if (!byPrimary[p]) byPrimary[p] = n;                   // 同じ言語が複数あるときは、先に並んでいるほう
    });
    const btnOf = (name) => Array.from(grid.querySelectorAll('.start-opt')).find((b) => b.value === name);

    // ---- 旗 ----
    function showPin(name) {
        const g = GEO[name]; if (!g) return;
        const b = btnOf(name), fl = b && b.querySelector('.fl');
        pin.querySelector('.geo-flag').textContent = fl ? fl.textContent : '📍';
        pin.classList.remove('geo-pop'); void pin.offsetWidth; pin.classList.add('geo-pop');   // 立ち上がる動きをやり直す
    }
    function fly(name, instant) {
        const g = GEO[name]; if (!g) return;
        window.GeoMap.flyTo(g[0], g[1], instant || reduce);
        showPin(name);
    }
    const focusFn = () => {
        const r = pin.getBoundingClientRect();
        return r.width ? { x: (r.left + r.width / 2) / window.innerWidth, y: (r.top + r.height / 2) / window.innerHeight } : null;
    };

    // ---- 言語設定・タイムゾーンから、おすすめを決める ----
    function tagToName(tag) {
        const t = String(tag || '').toLowerCase().replace('_', '-');
        const p = t.split('-')[0];
        if (p === 'zh') return byCode[/hant|tw|hk|mo/.test(t) ? 'zh-tw' : 'zh-cn'];
        const fix = { tl: 'fil', no: 'nb', nn: 'nb', iw: 'he', in: 'id' };
        return byCode[t] || byPrimary[fix[p] || p];
    }
    const prefs = () => (navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language]).map(tagToName).filter(Boolean);
    function countryOf(tzMap) {
        let tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
        if (tzMap && tzMap[tz]) return tzMap[tz];
        const t = String((navigator.languages || [navigator.language])[0] || '').split('-');
        return t.length > 1 ? t[t.length - 1].toUpperCase() : '';
    }
    function recommend(country) {
        const out = [];
        const add = (n) => { if (n && out.indexOf(n) < 0 && out.length < 4) out.push(n); };
        prefs().slice(0, 2).forEach(add);                      // 端末に設定してある言語（先頭の2つまで）
        names.map((n) => ({ n, i: GEO[n][2].split(' ').indexOf(country) })).filter((x) => x.i >= 0 && country)
            .sort((a, b) => a.i - b.i).forEach((x) => add(x.n));   // その国で使われる言語（その国が中心のものを先に）
        if (out.length < 2) add('English');                    // 1つしかないときは、世界でいちばん使われる English を並べる
        return out;
    }
    function renderRecommended(list) {
        if (!list.length) return null;
        const sec = document.createElement('section'); sec.className = 'region-group rec-group space-y-1';
        const h = document.createElement('h3'); h.className = 'text-xs font-semibold text-slate-400'; h.textContent = 'Recommended';
        const box = document.createElement('div'); box.className = 'grid grid-cols-2 gap-2';
        list.forEach((n) => {
            const b = btnOf(n); if (!b) return;
            const c = b.cloneNode(true);
            c.classList.remove('start-opt'); c.classList.add('rec-opt'); c.removeAttribute('data-search');   // 検索の絞り込みの対象にしない
            box.appendChild(c);
        });
        sec.appendChild(h); sec.appendChild(box);
        grid.insertBefore(sec, grid.firstChild);
        return sec;
    }

    // ---- タップ: 地図が動いて旗が立つのを見せてから、決定する ----
    let picking = false;
    document.addEventListener('click', (e) => {
        const b = e.target.closest ? e.target.closest('.start-opt, .rec-opt') : null;
        if (!b || b.dataset.geoGo || reduce || !GEO[b.value]) return;
        e.preventDefault();
        if (picking) return;
        picking = true;
        document.body.classList.add('geo-picking');
        fly(b.value);
        setTimeout(() => { b.dataset.geoGo = '1'; form.requestSubmit(b); }, 650);
    }, true);
    window.addEventListener('pageshow', () => {               // 戻るボタンで戻ってきたとき、途中の状態を元に戻す
        picking = false; document.body.classList.remove('geo-picking');
        document.querySelectorAll('[data-geo-go]').forEach((b) => b.removeAttribute('data-geo-go'));
    });

    // ---- スクロール・検索に合わせて動く ----
    let tm = 0;
    const later = (fn) => { clearTimeout(tm); tm = setTimeout(fn, 140); };
    grid.addEventListener('scroll', () => later(() => {
        const gr = grid.getBoundingClientRect(), cy = gr.top + gr.height * 0.35;
        let best = null, bd = 1e9;
        grid.querySelectorAll('.start-opt:not(.hidden)').forEach((b) => {
            const r = b.getBoundingClientRect();
            if (r.bottom < gr.top || r.top > gr.bottom) return;
            const d = Math.abs((r.top + r.bottom) / 2 - cy);
            if (d < bd) { bd = d; best = b; }
        });
        if (best && !picking) fly(best.value);
    }), { passive: true });
    const search = document.getElementById('start-search');
    if (search) search.addEventListener('input', () => {
        const q = search.value.trim();
        const rec = grid.querySelector('.rec-group');
        if (rec) rec.classList.toggle('hidden', !!q);          // 検索中は、おすすめを隠す（同じ言語が2回出ないように）
        later(() => { const f = grid.querySelector('.start-opt:not(.hidden)'); if (f && q && !picking) fly(f.value); });
    });

    // ---- はじめ ----
    window.GeoMap.init(canvas, focusFn);
    const first = (dataEl.dataset.current && GEO[dataEl.dataset.current] ? dataEl.dataset.current : null) || prefs()[0] || 'English';
    fly(first, true);
    document.body.classList.add('has-geo');
    window.GeoMap.resize();
    const tzUrl = dataEl.dataset.tz;
    const run = (tzMap) => {
        const sec = renderRecommended(recommend(countryOf(tzMap)));
        if (sec && !dataEl.dataset.current) { const first = sec.querySelector('.rec-opt'); if (first) fly(first.value, true); }
    };
    if (tzUrl && window.fetch) fetch(tzUrl).then((r) => (r.ok ? r.json() : null)).catch(() => null).then(run);
    else run(null);
})();
