// Earth モード（v1.17.42）のつなぎ。「List / Earth / Globe」の Earth を選んだときだけ、地球の部品（earth_gl.js・geo_earth.js・画像）を読み込んで、背景を丸い地球にする。
//  ・start 画面: 言語を選ぶ（または一覧を動かす）と、地球が回って、その国が、ヘッダーのピンの先に来る（start_geo.js の fly() が GeoEarth.flyTo を呼ぶ）
//  ・言語選び（/select-language）: ラジオボタンを選ぶと、地球が回って、その国がカードの上のピンの先に来る
// 画像や WebGL が使えなかったときは、List に戻す。List のあいだは、何も読み込まない。
(function () {
    const dataEl = document.getElementById('geo-data'), canvas = document.getElementById('earth-bg'), overlay = document.getElementById('earth-hl');
    if (!window.GeoModes || !dataEl || !canvas || !overlay || !dataEl.dataset.earth) return;
    const S = window.GeoStart, form = document.getElementById('lang-form');
    const card = document.querySelector('.start-card') || document.querySelector('.lg-card');
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let GEO = {}; try { GEO = JSON.parse(dataEl.textContent) || {}; } catch (e) {}
    let ready = null, on = false, markAt = null;
    const mark = document.getElementById('geo-mark');
    const loadJs = (src) => new Promise((res, rej) => { const s = document.createElement('script'); s.src = src; s.onload = res; s.onerror = rej; document.head.appendChild(s); });

    const focusFn = () => {
        if (S) return S.focusFn();                                // start: ヘッダーのピンの先
        const top = card.getBoundingClientRect().top, h = window.innerHeight;   // 言語選び: カードの上の縁
        return { x: 0.5, y: Math.max(72, top - 4) / h };
    };
    function boot() {
        if (ready) return ready;
        const files = [dataEl.dataset.earthGlJs, dataEl.dataset.earthJs];
        if (!S && dataEl.dataset.countriesJs) files.unshift(dataEl.dataset.countriesJs);   // 言語選びでは、国の形も、このときに読み込む
        ready = files.reduce((p, f) => p.then(() => loadJs(f)), Promise.resolve()).then(() => {
            if (!S && window.GeoCountries) window.GeoCountries.load(dataEl.dataset.countries);
            return window.GeoEarth.init({ canvas, overlay, src: dataEl.dataset.earth, focusFn, watch: card, onFail: () => window.GeoModes.fail('earth') });
        }).catch(() => false);
        return ready;
    }
    const current = () => {                                       // いま選んでいる言語 → 場所
        if (S) return S.picked() || S.first();
        const r = form && form.querySelector('input[name=target_lang]:checked');
        return r ? r.value : '';
    };
    function placeMark() {                                        // 言語選びでは、カードの上の縁に、ピンを立てる
        if (S || !mark || !markAt || !on) { if (mark && !S) mark.style.display = 'none'; return; }
        const f = focusFn(); mark.style.display = 'block';
        mark.style.transform = 'translate(' + (f.x * window.innerWidth).toFixed(1) + 'px,' + (f.y * window.innerHeight).toFixed(1) + 'px)';
    }
    function go(name, instant) {                                  // 言語 → 地球をその場所へ（言語選びでは、国も光らせる）
        const g = GEO[name]; if (!g) return;
        if (!S) {
            const row = form.querySelector('input[name=target_lang][value="' + name.replace(/"/g, '') + '"]'), lab = row && row.closest('label');
            if (window.GeoCountries) window.GeoCountries.setHighlight(g[2].split(' ').filter(Boolean));
            mark.querySelector('.geo-flag').textContent = lab && lab.querySelector('.fl') ? lab.querySelector('.fl').textContent : '';
            mark.querySelector('.geo-label').textContent = lab && lab.querySelector('.block') ? lab.querySelector('.block').textContent.trim() : name;
            mark.classList.remove('geo-pop'); void mark.offsetWidth; mark.classList.add('geo-pop');
            markAt = g;
        }
        window.GeoEarth.flyTo(g[0], g[1], instant || reduce);
        placeMark();
    }
    function enter() {
        on = true;
        document.body.classList.add('earth-mode');
        boot().then((ok) => {
            if (!on) return;
            if (!ok || !window.GeoEarth.show()) { window.GeoModes.fail('earth'); return; }
            if (!S) window.GeoEarth.onFrame(placeMark);
            go(current(), true);
        });
    }
    function leave() {
        on = false; markAt = null;
        document.body.classList.remove('earth-mode');
        if (window.GeoEarth) window.GeoEarth.hide();
        if (!S && mark) mark.style.display = 'none';
    }
    window.GeoModes.on((m, prev) => { if (m === 'earth') enter(); else if (prev === 'earth') leave(); });
    if (!S && form) form.addEventListener('change', (e) => { if (on && e.target && e.target.name === 'target_lang') go(e.target.value, false); });
    if (window.GeoModes.get() === 'earth') enter();
})();
