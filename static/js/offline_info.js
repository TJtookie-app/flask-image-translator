// 「オフライン」タブの上に、保存量を出す（v1.16.1: アプリ全体の目安、v1.16.2: オフライン用の合計と、言語パックごと）。
// アプリ全体: navigator.storage.estimate() の usage（言語パック・履歴・画像の保存などの合計）。
// オフライン用の合計: OfflineSize.measure()（offline_size.js）が、保存されたファイルの大きさを足す。
(function () {
    let seq = 0;
    const $i = (id) => document.getElementById(id);
    const fmt = (b) => (typeof OfflineSize !== 'undefined' ? OfflineSize.fmt(b) : Math.round(b / 1048576) + ' MB');
    function paint(id, text) { const el = $i(id); if (el) el.textContent = text; }

    function paintApp() {
        if (!(navigator.storage && navigator.storage.estimate)) { paint('offline-storage', ''); return Promise.resolve(); }
        return navigator.storage.estimate().then(e => {
            if (!e || typeof e.usage !== 'number') { paint('offline-storage', ''); return; }
            let t = (UI.omt_storage || '').replace('{n}', fmt(e.usage));
            if (typeof e.quota === 'number' && e.quota > 0) t += ' ' + (UI.omt_storage_of || '').replace('{q}', fmt(e.quota));
            paint('offline-storage', t.trim());
        }).catch(() => paint('offline-storage', ''));
    }

    function paintOffline() {
        if (typeof OfflineSize === 'undefined') return Promise.resolve();
        const mine = ++seq;
        return OfflineSize.measure().then(m => {
            if (mine !== seq) return;                       // もっと新しい測り直しがあれば、古い結果は捨てる
            if (!m.total) { paint('offline-total', UI.omt_total_none || ''); paint('offline-parts', ''); }
            else {
                paint('offline-total', (UI.omt_total || '').replace('{n}', fmt(m.total)));
                paint('offline-parts', (UI.omt_total_parts || '').replace('{a}', fmt(m.modelsTotal)).replace('{b}', fmt(m.ocr)).replace('{c}', fmt(m.engine)));
            }
            document.querySelectorAll('#omt-card .omt-row').forEach(row => {
                const n = m.models[row.getAttribute('data-pair')] || 0, el = row.querySelector('.omt-size');
                if (!el) return;
                el.textContent = n ? (UI.omt_row_size || '').replace('{n}', fmt(n)) : '';
                el.classList.toggle('hidden', !n);
            });
        }).catch(() => {});
    }

    window.showOfflineInfo = function () {
        if (!$i('offline-storage')) return Promise.resolve();
        return Promise.all([paintOffline(), paintApp()]);
    };
    // 言語パックを足したり消したりしたら、いまオフラインのタブが開いていれば数字を取り直す
    document.addEventListener('omt-changed', () => {
        if (typeof histFilter === 'string' && histFilter === 'offline') window.showOfflineInfo();
    });
})();
