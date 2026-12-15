// 国の形（v1.17.36）: static/geo/countries.json（tools/build_countries.py で作る）を読み、
//  ・地図の上に、選んだ言語の国（またはタップした国）を色で光らせる
//  ・タップした場所が、どの国かを調べる
// window.GeoCountries として使う。形がまだ読み込めていなくても、光らせる指定は覚えておき、読み込めたら描く。
(function () {
    const countries = {};                  // code -> { name, rings: [Float64Array([lon, lat, ...])], bbox: [minLon, minLat, maxLon, maxLat], path }
    let want = [];                         // いま光らせたい国コード
    let loaded = false;
    const listeners = [];                  // 光らせる国が変わった・形が読み込めたときに呼ぶ（Earth: geo_earth.js が、自分で線を描く）
    const notify = () => listeners.forEach((fn) => fn());

    function decode(code, name, rawRings) {
        const rings = rawRings.map((d) => {
            const a = new Float64Array(d.length); let x = 0, y = 0;
            for (let i = 0; i < d.length; i += 2) { x += d[i]; y += d[i + 1]; a[i] = x / 100; a[i + 1] = y / 100; }   // 差で並べてあるので、足して元に戻す
            return a;
        });
        const bbox = [180, 90, -180, -90];
        rings.forEach((r) => { for (let i = 0; i < r.length; i += 2) {
            if (r[i] < bbox[0]) bbox[0] = r[i]; if (r[i + 1] < bbox[1]) bbox[1] = r[i + 1];
            if (r[i] > bbox[2]) bbox[2] = r[i]; if (r[i + 1] > bbox[3]) bbox[3] = r[i + 1];
        } });
        countries[code] = { name, rings, bbox, path: null };
    }
    function pathOf(c) {
        if (!c.path) {
            c.path = new Path2D();
            c.rings.forEach((r) => { c.path.moveTo(r[0], r[1]); for (let i = 2; i < r.length; i += 2) c.path.lineTo(r[i], r[i + 1]); c.path.closePath(); });
        }
        return c.path;
    }
    function inRing(r, lon, lat) {         // 点が輪郭の中にあるか（光線を飛ばして交差の数を数える）
        let inside = false;
        for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) {
            const xi = r[i], yi = r[i + 1], xj = r[j], yj = r[j + 1];
            if ((yi > lat) !== (yj > lat) && lon < (xj - xi) * (lat - yi) / (yj - yi) + xi) inside = !inside;
        }
        return inside;
    }
    function at(lat, lon) {
        const x = ((lon + 180) % 360 + 360) % 360 - 180;
        for (const code in countries) {
            const c = countries[code], b = c.bbox;
            if (x < b[0] || x > b[2] || lat < b[1] || lat > b[3]) continue;
            if (c.rings.some((r) => inRing(r, x, lat))) return code;
        }
        return null;
    }

    function load(url) {
        if (!url || !window.fetch) return;
        fetch(url).then((r) => (r.ok ? r.json() : null)).then((d) => {
            if (!d) return;
            Object.keys(d).forEach((code) => decode(code, d[code][0], d[code][1]));
            loaded = true;
            if (window.GeoMap) window.GeoMap.redraw();
            notify();
        }).catch(() => {});
    }
    function setHighlight(codes) { want = codes || []; if (window.GeoMap) window.GeoMap.redraw(); notify(); }

    // 地図の上に、光らせる国を描く（geo_map.js が、地図の画像のあとに呼ぶ）
    function layer(ctx, v) {
        if (!loaded || !want.length) return;
        const k = v.s * v.dpr;
        const o = v.o || {};
        ctx.lineJoin = 'round'; ctx.lineWidth = 1.6 / v.s;
        ctx.fillStyle = 'rgba(251, 191, 36, ' + o.hlFill + ')'; ctx.strokeStyle = 'rgba(251, 191, 36, ' + o.hlStroke + ')';
        if (o.glow) { ctx.shadowColor = 'rgba(251, 191, 36, .85)'; ctx.shadowBlur = o.glow * v.dpr; }   // 国境線のまわりを光らせる
        want.forEach((code) => {
            const c = countries[code]; if (!c) return;
            const p = pathOf(c);
            [-360, 0, 360].forEach((off) => {                  // 左右にくり返される地図の、見えているぶんだけ描く
                if (c.bbox[2] + off < v.left || c.bbox[0] + off > v.left + v.visW) return;
                ctx.setTransform(k, 0, 0, -k, (off - v.left) * k, v.top * k);
                ctx.fill(p); ctx.stroke(p);
            });
        });
    }
    if (window.GeoMap) window.GeoMap.addLayer(layer);

    window.GeoCountries = { load, setHighlight, at, onChange: (fn) => listeners.push(fn), current: () => want, rings: (code) => (countries[code] ? countries[code].rings : null), name: (code) => (countries[code] ? countries[code].name : ''), has: (code) => !!countries[code] };
})();
