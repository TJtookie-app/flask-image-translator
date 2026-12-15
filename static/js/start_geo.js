// start 画面の背景エフェクトと「おすすめ」（v1.17.33、二段階の選び方は v1.17.34、国の色・地球モードとのつなぎは v1.17.36）。位置情報は使わない（端末の言語設定とタイムゾーンだけで、端末の中で決める）。
//  ・1回目のタップは「選ぶ」だけ: 背景の地図がその場所へ動き、赤いピンが落ちて、カードに ✓ が付く。下の帯のボタン、または、選んだカードをもう一度タップで決定
//  ・リストをスクロール／検索すると（まだ選んでいないとき）、地図も、その言語の場所へゆっくり動く
//  ・上に「Recommended」（言語設定とタイムゾーンから、よく使われそうな言語を最大4つ）を出す。下の全言語は、これまでどおり選べる
(function () {
    const dataEl = document.getElementById('geo-data');
    const grid = document.getElementById('start-grid');
    const form = document.getElementById('start-form');
    const canvas = document.getElementById('geo-bg');
    const pin = document.getElementById('geo-pin');
    const bar = document.getElementById('geo-confirm');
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
    const allBtns = () => Array.from(document.querySelectorAll('.start-opt, .rec-opt, .geo-chip'));   // .geo-chip は、地球モードの下の帯の候補（geo_explore.js）
    const btnOf = (name) => Array.from(grid.querySelectorAll('.start-opt')).find((b) => b.value === name);
    const nativeOf = (b) => { const n = b && b.querySelector('span[dir]'); return n ? n.textContent : ''; };
    const flagOf = (b) => { const f = b && b.querySelector('.fl'); return f ? f.textContent : ''; };

    // ---- ピン（赤いしずく。先が、その言語の場所を指す） ----
    function showPin(name) {
        if (!GEO[name]) return;
        const b = btnOf(name);
        pin.querySelector('.geo-flag').textContent = flagOf(b);   // 旗の絵文字が無い言語は、空（赤い点になる）
        pin.querySelector('.geo-label').textContent = nativeOf(b);
        pin.classList.remove('geo-pop'); void pin.offsetWidth; pin.classList.add('geo-pop');   // 落ちる動きをやり直す
    }
    const countriesOf = (name) => (GEO[name] ? GEO[name][2].split(' ').filter(Boolean) : []);
    function fly(name, instant) {
        const g = GEO[name]; if (!g) return;
        const earth = window.GeoEarth && window.GeoEarth.isOn();       // Earth のときは、平らな地図は動かさず、地球を回す（v1.17.42）
        window.GeoMap.flyTo(g[0], g[1], instant || reduce || earth);
        if (earth) window.GeoEarth.flyTo(g[0], g[1], instant || reduce);
        if (window.GeoCountries) window.GeoCountries.setHighlight(countriesOf(name));   // その言語が使われている国を光らせる
        showPin(name);
    }
    const focusFn = () => {                                       // ピンの先（pin は大きさ0の目印）が、地図の中心
        if (!pin.offsetParent) return null;
        const r = pin.getBoundingClientRect();
        return { x: r.left / window.innerWidth, y: r.top / window.innerHeight };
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

    // ---- 二段階の選び方: 1回目＝選ぶ（地図が動く・✓）、2回目（帯のボタン／もう一度のタップ）＝決定 ----
    let picked = null, picking = false;
    const pickFns = [], resetFns = [];
    function pick(name, stay) {                                  // stay: 地図を動かさない（地球モードで、タップした場所の候補から選んだとき）
        picked = name;
        allBtns().forEach((b) => b.classList.toggle('is-picked', b.value === name));
        const b = btnOf(name);
        bar.querySelector('.geo-c-flag').textContent = flagOf(b);
        bar.querySelector('.geo-c-native').textContent = nativeOf(b);
        bar.querySelector('.geo-c-name').textContent = name;
        bar.classList.remove('show'); void bar.offsetWidth; bar.classList.add('show');
        if (stay) { if (window.GeoCountries) window.GeoCountries.setHighlight(countriesOf(name)); showPin(name); } else fly(name);
        pickFns.forEach((fn) => fn(name, !!stay));
    }
    function clearPick() {
        picked = null; bar.classList.remove('show');
        allBtns().forEach((b) => b.classList.remove('is-picked'));
    }
    function confirmPick() {
        const b = picked && btnOf(picked);
        if (!b || picking) return;
        picking = true;
        document.body.classList.add('geo-picking');
        b.dataset.geoGo = '1';
        form.requestSubmit(b);
    }
    document.addEventListener('click', (e) => {
        const b = e.target.closest ? e.target.closest('.start-opt, .rec-opt, .geo-chip') : null;
        if (!b || b.dataset.geoGo || !GEO[b.value]) return;
        e.preventDefault();
        if (picking) return;
        if (picked === b.value) confirmPick(); else pick(b.value, b.classList.contains('geo-chip'));
    }, true);
    document.getElementById('geo-ok').addEventListener('click', confirmPick);
    window.addEventListener('pageshow', () => {               // 戻るボタンで戻ってきたとき、途中の状態を元に戻す
        picking = false; picked = null; bar.classList.remove('show'); document.body.classList.remove('geo-picking');
        allBtns().forEach((b) => { b.classList.remove('is-picked'); b.removeAttribute('data-geo-go'); });
        resetFns.forEach((fn) => fn());
    });

    // 地球モード（geo_explore.js）が使う入口
    window.GeoStart = {
        GEO, names, btnOf, nativeOf, flagOf, focusFn, countriesOf,
        pick, fly, confirmPick, clearPick, picked: () => picked, busy: () => picking,
        first: () => (dataEl.dataset.current && GEO[dataEl.dataset.current] ? dataEl.dataset.current : null) || prefs()[0] || 'English',
        onPick: (fn) => pickFns.push(fn), onReset: (fn) => resetFns.push(fn),
    };

    // ---- スクロール・検索に合わせて動く（まだ選んでいないとき） ----
    let tm = 0;
    const later = (fn) => { clearTimeout(tm); tm = setTimeout(fn, 140); };
    grid.addEventListener('scroll', () => later(() => {
        if (picked) return;
        const gr = grid.getBoundingClientRect(), cy = gr.top + gr.height * 0.35;
        let best = null, bd = 1e9;
        grid.querySelectorAll('.start-opt:not(.hidden)').forEach((b) => {
            const r = b.getBoundingClientRect();
            if (r.bottom < gr.top || r.top > gr.bottom) return;
            const d = Math.abs((r.top + r.bottom) / 2 - cy);
            if (d < bd) { bd = d; best = b; }
        });
        if (best) fly(best.value);
    }), { passive: true });
    const search = document.getElementById('start-search');
    if (search) search.addEventListener('input', () => {
        const q = search.value.trim();
        const rec = grid.querySelector('.rec-group');
        if (rec) rec.classList.toggle('hidden', !!q);          // 検索中は、おすすめを隠す（同じ言語が2回出ないように）
        later(() => { const f = grid.querySelector('.start-opt:not(.hidden)'); if (f && q && !picked) fly(f.value); });
    });

    // ---- はじめ ----
    window.GeoMap.init(canvas, focusFn);
    if (window.GeoCountries) window.GeoCountries.load(dataEl.dataset.countries);   // 国の形（あとから読み込む。読めるまでは、色が付かないだけ）
    const first = window.GeoStart.first();
    document.body.classList.add('has-geo');
    fly(first, true);
    window.GeoMap.resize();
    window.addEventListener('scroll', window.GeoMap.refocus, { passive: true });   // ピンはカードと一緒に動くので、地図の中心も合わせ直す
    window.addEventListener('load', window.GeoMap.refocus);
    const card = document.querySelector('.start-card');
    if (card && window.ResizeObserver) new ResizeObserver(() => window.GeoMap.refocus()).observe(card);   // 検索などでカードの大きさが変わったときも
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(window.GeoMap.refocus);
    const tzUrl = dataEl.dataset.tz;
    const run = (tzMap) => {
        const sec = renderRecommended(recommend(countryOf(tzMap)));
        if (sec && !dataEl.dataset.current && !picked && !document.body.classList.contains('geo-explore')) { const f = sec.querySelector('.rec-opt'); if (f) fly(f.value, true); }
    };
    if (tzUrl && window.fetch) fetch(tzUrl).then((r) => (r.ok ? r.json() : null)).catch(() => null).then(run);
    else run(null);
})();
