// 地図でタップした場所の候補の言語を出す（start 画面の Globe と、言語選びの画面で共通。v1.17.39）。
// GEO は { 英語名: [緯度, 経度, "国コード 国コード ...", 音声コード] }（language_geo.py の start_geo()）。
(function () {
    const km = (a, b, c, d) => {                                 // 2点の距離（km）
        const r = Math.PI / 180, h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
        return 12742 * Math.asin(Math.sqrt(h));
    };
    const flagOfCode = (cc) => (/^[A-Z]{2}$/.test(cc || '') ? String.fromCodePoint(0x1F1E6 + cc.charCodeAt(0) - 65, 0x1F1E6 + cc.charCodeAt(1) - 65) : '');
    // その国で使われる言語を先に（国コードの並びの前のほうが先、同じなら近い順）。なければ約650km以内の言語。
    // 海のまん中などで1つも無いときは、いちばん近い3つ。最大8つ。
    function find(GEO, names, lat, lon, code) {
        const all = names.filter((n) => GEO[n]).map((n) => {
            const g = GEO[n], d = km(lat, lon, g[0], g[1]), i = code ? g[2].split(' ').indexOf(code) : -1;
            return { n, k: i >= 0 ? i * 1500 + d : (d < 650 ? 100000 + d : 1e9 + d) };
        }).sort((a, b) => a.k - b.k);
        const near = all.filter((x) => x.k < 1e9);
        return (near.length ? near.slice(0, 8) : all.slice(0, 3)).map((x) => x.n);
    }
    window.GeoCands = { find, km, flagOfCode };
})();
