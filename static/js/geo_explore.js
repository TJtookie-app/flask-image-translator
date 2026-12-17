// 地球モード（v1.17.36。v1.17.42 から「List / Globe」の Globe）。Globe では、一覧を隠して地図を大きく見せ、
//  ・地図をなでて動かし、つまんで拡大縮小（geo_touch.js）
//  ・タップした場所の国を光らせ、その国で使われている言語（と、近くの言語）を、下の帯に候補として出す
//  ・候補を1回タップで選ぶ（赤いピンが立つ）、もう一度タップか「Select」で決定（List と同じ二段階）
// 位置情報は使わない。タップした場所は、端末の中だけで調べる。window.GeoStart（start_geo.js）が先に読み込まれていること。
(function () {
    const S = window.GeoStart, M = window.GeoMap, C = window.GeoCountries, T = window.GeoTouch;
    const dock = document.getElementById('geo-dock');
    const chips = document.getElementById('geo-chips'), hint = document.getElementById('geo-hint'), mark = document.getElementById('geo-mark');
    const bar = document.getElementById('geo-confirm'), form = document.getElementById('start-form'), card = document.querySelector('.start-card');
    if (!S || !M || !C || !T || !window.GeoCands || !window.GeoModes || !dock || !chips || !mark || !bar || !form || !card) return;
    const LIST_SCALE = 6.5, EXPLORE_SCALE = 4;
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let on = false, markAt = null, tapPt = null;

    const flagOfCode = window.GeoCands.flagOfCode;
    const centerFn = () => {                                     // カード（上）と帯（下）のあいだの、まん中
        const top = card.getBoundingClientRect().bottom, bot = dock.getBoundingClientRect().top, h = window.innerHeight;
        return { x: 0.5, y: Math.max(0.3, Math.min(0.7, (top + bot) / 2 / h)) };
    };

    // ---- 動く赤いピン（タップした場所、または、選んだ言語の場所） ----
    function setMark(lat, lon, flag, label) {
        markAt = { lat, lon };
        mark.querySelector('.geo-flag').textContent = flag;
        mark.querySelector('.geo-label').textContent = label;
        mark.classList.remove('geo-pop'); void mark.offsetWidth; mark.classList.add('geo-pop');
        placeMark();
    }
    function placeMark() {
        if (!on || !markAt) { mark.style.display = 'none'; return; }
        const p = M.locate(markAt.lat, markAt.lon);
        mark.style.display = 'block';
        mark.style.transform = 'translate(' + p.x.toFixed(1) + 'px,' + p.y.toFixed(1) + 'px)';
    }
    M.onFrame(placeMark);

    // ---- タップした場所の候補（その国で使われる言語を先に。なければ、近い言語） ----
    const candidates = (lat, lon, code) => window.GeoCands.find(S.GEO, S.names, lat, lon, code);
    function showChips(list, code) {
        chips.replaceChildren();
        list.forEach((n) => {
            const b = S.btnOf(n); if (!b) return;
            const c = b.cloneNode(true);
            c.classList.remove('start-opt', 'is-picked'); c.classList.add('geo-chip'); c.removeAttribute('data-search');
            if (n === S.picked()) c.classList.add('is-picked');
            if (code && window.LangShare) window.LangShare.tag(c, code, n);   // その国での割合（lang_share.js）
            chips.appendChild(c);
        });
        chips.scrollLeft = 0;
        hint.hidden = chips.children.length > 0;
    }
    function selectPoint(pt) {                                   // 地図の上の1点を選ぶ（タップ、または「Near me」）
        if (!on || S.busy()) return;
        const code = C.at(pt.lat, pt.lon);
        S.clearPick();
        tapPt = pt;
        C.setHighlight(code ? [code] : []);
        setMark(pt.lat, pt.lon, code ? flagOfCode(code) : '', code ? C.name(code) : '');
        const L = window.LangShare, show = () => showChips(L && code ? L.merge(code, candidates(pt.lat, pt.lon, code), (n) => !!S.btnOf(n)) : candidates(pt.lat, pt.lon, code), code);
        show();
        if (L && code && !L.ready()) L.load().then(() => { if (tapPt === pt && !S.picked()) show(); });   // 割合のデータが、まだ読めていなかったとき
    }
    T.onTap((x, y) => selectPoint(M.unproject(x, y)));
    // geo_locate.js（「Near me」）が使う入口。押されたときだけ、現在地が渡される
    window.GeoExplore = { goTo: (lat, lon) => { if (!on) return; M.flyTo(lat, lon, reduce, 5); selectPoint({ lat, lon }); }, isOn: () => on };
    S.onPick((name, stay) => {
        if (!on) return;
        const g = S.GEO[name], b = S.btnOf(name);
        const at = stay && tapPt ? tapPt : { lat: g[0], lon: g[1] };   // 候補から選んだときは、タップした場所のまま
        setMark(at.lat, at.lon, S.flagOf(b), S.nativeOf(b));
        if (!chips.querySelector('.geo-chip')) showChips([name]);
    });
    S.onReset(() => { markAt = null; tapPt = null; placeMark(); showChips([]); });

    // ---- List ⇄ Globe ----
    function enter(instant) {
        on = true;
        document.body.classList.add('geo-explore');
        dock.appendChild(bar);                                   // 決定の帯は、下の帯（カードの外）の中へ
        M.setFocusFn(centerFn);
        const p = S.picked(), name = p || S.first(), g = S.GEO[name];
        if (!p) { C.setHighlight([]); markAt = null; tapPt = null; showChips([]); }
        else { showChips([p]); setMark(g[0], g[1], S.flagOf(S.btnOf(p)), S.nativeOf(S.btnOf(p))); }
        M.flyTo(g[0], g[1], instant || reduce, EXPLORE_SCALE);
        placeMark();
    }
    function leave() {
        on = false; T.stop();
        document.body.classList.remove('geo-explore');
        form.appendChild(bar); placeMark();
        M.setFocusFn(S.focusFn);
        M.setScale(LIST_SCALE, reduce);
        S.fly(S.picked() || S.first(), reduce);
        if (!S.picked()) C.setHighlight([]);
    }
    window.GeoModes.on((m, prev) => { if (m === 'globe') enter(false); else if (on) leave(); });   // List / Globe の切り替え（geo_modes.js）

    // ---- 拡大縮小ボタン ----
    const zoom = (f) => { T.stop(); M.setScale(M.state().scale * f, reduce); };
    document.getElementById('geo-zin').addEventListener('click', () => zoom(1.5));
    document.getElementById('geo-zout').addEventListener('click', () => zoom(1 / 1.5));
    if (window.ResizeObserver) new ResizeObserver(() => { if (on) M.refocus(); }).observe(dock);

    if (window.GeoModes.get() === 'globe') enter(true);                  // 覚えていたのが Globe なら、はじめから Globe（設定の「地球モード」がオフなら、geo_modes.js が List にしている）
})();
