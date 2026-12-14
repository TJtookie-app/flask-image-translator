// 地球モード（v1.17.36）: 「List ⇄ Globe」のスイッチ。Globe では、一覧を隠して地図を大きく見せ、
//  ・地図をなでて動かし、つまんで拡大縮小（geo_touch.js）
//  ・タップした場所の国を光らせ、その国で使われている言語（と、近くの言語）を、下の帯に候補として出す
//  ・候補を1回タップで選ぶ（赤いピンが立つ）、もう一度タップか「Select」で決定（List と同じ二段階）
// 位置情報は使わない。タップした場所は、端末の中だけで調べる。window.GeoStart（start_geo.js）が先に読み込まれていること。
(function () {
    const S = window.GeoStart, M = window.GeoMap, C = window.GeoCountries, T = window.GeoTouch;
    const sw = document.getElementById('geo-switch'), dock = document.getElementById('geo-dock');
    const chips = document.getElementById('geo-chips'), hint = document.getElementById('geo-hint'), mark = document.getElementById('geo-mark');
    const bar = document.getElementById('geo-confirm'), form = document.getElementById('start-form'), card = document.querySelector('.start-card');
    if (!S || !M || !C || !T || !sw || !dock || !chips || !mark || !bar || !form || !card) return;
    const KEY = 'tl_geo_mode_v1', LIST_SCALE = 6.5, EXPLORE_SCALE = 4;
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let on = false, markAt = null, tapPt = null;

    const km = (a, b, c, d) => {                                 // 2点の距離（km）
        const r = Math.PI / 180, h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
        return 12742 * Math.asin(Math.sqrt(h));
    };
    const flagOfCode = (cc) => (/^[A-Z]{2}$/.test(cc) ? String.fromCodePoint(0x1F1E6 + cc.charCodeAt(0) - 65, 0x1F1E6 + cc.charCodeAt(1) - 65) : '');
    const centerFn = () => {                                     // カード（上）と帯（下）のあいだの、まん中
        const top = card.getBoundingClientRect().bottom, bot = dock.getBoundingClientRect().top, h = window.innerHeight;
        return { x: 0.5, y: Math.max(0.3, Math.min(0.7, (top + bot) / 2 / h)) };
    };
    const store = (v) => { try { localStorage.setItem(KEY, v); } catch (e) {} };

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
    function candidates(lat, lon, code) {
        const all = S.names.map((n) => {
            const g = S.GEO[n], d = km(lat, lon, g[0], g[1]), i = code ? g[2].split(' ').indexOf(code) : -1;
            return { n, d, k: i >= 0 ? i * 1500 + d : (d < 650 ? 100000 + d : 1e9 + d) };
        }).sort((a, b) => a.k - b.k);
        const near = all.filter((x) => x.k < 1e9);
        return (near.length ? near.slice(0, 8) : all.slice(0, 3)).map((x) => x.n);   // 海のまん中などは、いちばん近い3つ
    }
    function showChips(list) {
        chips.replaceChildren();
        list.forEach((n) => {
            const b = S.btnOf(n); if (!b) return;
            const c = b.cloneNode(true);
            c.classList.remove('start-opt', 'is-picked'); c.classList.add('geo-chip'); c.removeAttribute('data-search');
            if (n === S.picked()) c.classList.add('is-picked');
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
        showChips(candidates(pt.lat, pt.lon, code));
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
        on = true; store('globe');
        document.body.classList.add('geo-explore'); sw.setAttribute('aria-checked', 'true');
        dock.appendChild(bar);                                   // 決定の帯は、下の帯（カードの外）の中へ
        M.setFocusFn(centerFn);
        const p = S.picked(), name = p || S.first(), g = S.GEO[name];
        if (!p) { C.setHighlight([]); markAt = null; tapPt = null; showChips([]); }
        else { showChips([p]); setMark(g[0], g[1], S.flagOf(S.btnOf(p)), S.nativeOf(S.btnOf(p))); }
        M.flyTo(g[0], g[1], instant || reduce, EXPLORE_SCALE);
        placeMark();
    }
    function leave() {
        on = false; store('list'); T.stop();
        document.body.classList.remove('geo-explore'); sw.setAttribute('aria-checked', 'false');
        form.appendChild(bar); placeMark();
        M.setFocusFn(S.focusFn);
        M.setScale(LIST_SCALE, reduce);
        S.fly(S.picked() || S.first(), reduce);
        if (!S.picked()) C.setHighlight([]);
    }
    sw.addEventListener('click', () => (on ? leave() : enter(false)));

    // ---- 拡大縮小ボタン ----
    const zoom = (f) => { T.stop(); M.setScale(M.state().scale * f, reduce); };
    document.getElementById('geo-zin').addEventListener('click', () => zoom(1.5));
    document.getElementById('geo-zout').addEventListener('click', () => zoom(1 / 1.5));
    if (window.ResizeObserver) new ResizeObserver(() => { if (on) M.refocus(); }).observe(dock);

    let saved = ''; try { saved = localStorage.getItem(KEY) || ''; } catch (e) {}
    if (saved === 'globe') enter(true);
})();
