// 言語選びの画面（/select-language）の「List / Globe」の Globe（v1.17.39）。Globe では、地図をタップして、その場所の言語を選ぶ。
// 選んだ言語は、ふだんの一覧と同じ（ラジオボタン）。決定は、いつもの確定ボタン。位置情報は使わない。
// 地図のコードと画像（約0.8MB）は、Globe を初めて開くときに読み込む（開いただけでは読み込まない）。
(function () {
    const dataEl = document.getElementById('geo-data');
    const dock = document.getElementById('geo-dock'), chips = document.getElementById('geo-chips'), hint = document.getElementById('geo-hint');
    const mark = document.getElementById('geo-mark'), canvas = document.getElementById('geo-bg');
    const form = document.getElementById('lang-form'), ok = document.getElementById('lang-confirm'), card = document.querySelector('.lg-card');
    if (!window.GeoModes || !dataEl || !dock || !chips || !mark || !canvas || !form || !ok || !card) return;
    const SCALE = 4;
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let off = false; try { off = JSON.parse(localStorage.getItem('tl_settings_v1') || '{}').globe === false; } catch (e) {}   // 設定の「地球モード」
    if (off) return;                                             // （切り替えの表示は、geo_modes.js が隠している）
    let GEO = {}; try { GEO = JSON.parse(dataEl.textContent) || {}; } catch (e) {}
    const radios = Array.from(form.querySelectorAll('input[name=target_lang]')), info = {};
    radios.forEach((r) => {                                      // 言語ごとの、旗・母語名（一覧の表示から読む）
        const l = r.closest('label'), n = l && l.querySelector('.block');
        if (!info[r.value]) info[r.value] = { flag: (l.querySelector('.fl') || {}).textContent || '', native: n ? n.textContent.trim() : r.value };
    });
    const names = Object.keys(GEO).filter((n) => info[n]);
    let M, C, T, GC, ready = null, on = false, markAt = null, tapPt = null;

    const loadJs = (src) => new Promise((res, rej) => { const s = document.createElement('script'); s.src = src; s.onload = res; s.onerror = rej; document.head.appendChild(s); });
    function boot() {
        if (!ready) ready = ['mapJs', 'countriesJs', 'touchJs', 'candsJs'].reduce((p, k) => p.then(() => loadJs(dataEl.dataset[k])), Promise.resolve()).then(() => {
            M = window.GeoMap; C = window.GeoCountries; T = window.GeoTouch; GC = window.GeoCands;
            canvas.dataset.src = dataEl.dataset.src;
            M.init(canvas, centerFn); M.onFrame(placeMark);
            C.load(dataEl.dataset.countries);
            T.onTap((x, y) => selectPoint(M.unproject(x, y)));
        });
        return ready;
    }
    const centerFn = () => {                                     // カード（上）と帯（下）のあいだの、まん中
        const top = card.getBoundingClientRect().bottom, bot = dock.getBoundingClientRect().top, h = window.innerHeight;
        return { x: 0.5, y: Math.max(0.3, Math.min(0.7, (top + bot) / 2 / h)) };
    };
    const current = () => { const r = radios.find((x) => x.checked); return r ? r.value : ''; };

    function setMark(lat, lon, flag, label) {
        markAt = { lat, lon };
        mark.querySelector('.geo-flag').textContent = flag;
        mark.querySelector('.geo-label').textContent = label;
        mark.classList.remove('geo-pop'); void mark.offsetWidth; mark.classList.add('geo-pop');
        placeMark();
    }
    function placeMark() {
        if (!on || !markAt || !M) { mark.style.display = 'none'; return; }
        const p = M.locate(markAt.lat, markAt.lon);
        mark.style.display = 'block';
        mark.style.transform = 'translate(' + p.x.toFixed(1) + 'px,' + p.y.toFixed(1) + 'px)';
    }
    function showChips(list, code) {
        chips.replaceChildren();
        list.forEach((n) => {
            const b = document.createElement('button'), f = document.createElement('span'), a = document.createElement('span'), e = document.createElement('span');
            b.type = 'button'; b.className = 'geo-chip lg-chip'; b.value = n;
            f.className = 'fl'; f.textContent = info[n].flag; a.className = 'lg-n'; a.textContent = info[n].native; e.className = 'lg-e'; e.textContent = n;
            b.append(f, a, e);
            if (n === current()) b.classList.add('is-picked');
            if (code && window.LangShare) window.LangShare.tag(b, code, n);   // その国での割合（lang_share.js）
            chips.appendChild(b);
        });
        chips.scrollLeft = 0;
        hint.hidden = chips.children.length > 0;
    }
    function choose(name) {                                      // 候補を選ぶ（ラジオを選ぶ。決定は、確定ボタン）
        const r = radios.find((x) => x.value === name); if (!r) return;
        r.checked = true;
        chips.querySelectorAll('.geo-chip').forEach((c) => c.classList.toggle('is-picked', c.value === name));
        C.setHighlight(GEO[name][2].split(' ').filter(Boolean));
        const at = tapPt || { lat: GEO[name][0], lon: GEO[name][1] };
        setMark(at.lat, at.lon, info[name].flag, info[name].native);
    }
    function selectPoint(pt) {
        if (!on) return;
        const code = C.at(pt.lat, pt.lon);
        tapPt = pt;
        C.setHighlight(code ? [code] : []);
        setMark(pt.lat, pt.lon, GC.flagOfCode(code), code ? C.name(code) : '');
        const L = window.LangShare, show = () => showChips(L && code ? L.merge(code, GC.find(GEO, names, pt.lat, pt.lon, code), (n) => !!info[n]) : GC.find(GEO, names, pt.lat, pt.lon, code), code);
        show();
        if (L && code && !L.ready()) L.load().then(() => { if (tapPt === pt) show(); });
    }
    chips.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('.geo-chip'); if (b) choose(b.value); });

    function enter(instant) {
        on = true;
        document.body.classList.add('has-geo', 'geo-explore');
        dock.appendChild(ok);                                    // 確定ボタンは、下の帯（カードの外）へ。form="lang-form" なので、そのまま送れる
        boot().then(() => {
            if (!on) return;
            M.setFocusFn(centerFn);
            const c = current(), g = GEO[c];
            if (g) { M.setScale(SCALE, true); M.flyTo(g[0], g[1], true); tapPt = null; showChips([c]); choose(c); }
            else { M.setScale(SCALE, true); M.flyTo(25, 20, true); C.setHighlight([]); showChips([]); }
        }).catch(() => leave());                                 // 地図が読み込めなければ、List に戻す
    }
    function leave() {
        on = false;
        if (T) T.stop();
        document.body.classList.remove('has-geo', 'geo-explore');
        form.appendChild(ok); placeMark();
        const r = radios.find((x) => x.checked); if (r) r.closest('label').scrollIntoView({ block: 'nearest' });
    }
    window.GeoModes.on((m, prev) => { if (m === 'globe') enter(false); else if (on) leave(); });   // List / Globe の切り替え（geo_modes.js）
    const zoom = (f) => { if (M) { T.stop(); M.setScale(M.state().scale * f, reduce); } };
    document.getElementById('geo-zin').addEventListener('click', () => zoom(1.5));
    document.getElementById('geo-zout').addEventListener('click', () => zoom(1 / 1.5));
    if (window.GeoModes.get() === 'globe') enter(true);
})();
