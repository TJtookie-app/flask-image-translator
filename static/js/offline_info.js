// 「オフライン」タブの上に、この端末に保存している量の目安を出す（v1.16.1）。
// navigator.storage.estimate() の usage は、このアプリ全体（言語パック・履歴・画像の保存など）の合計。
(function () {
    function fmt(bytes) {
        const mb = bytes / (1024 * 1024);
        if (mb >= 1024) return (mb / 1024).toFixed(1) + ' GB';
        return Math.max(1, Math.round(mb)) + ' MB';
    }
    function paint(text) {
        const el = document.getElementById('offline-storage');
        if (el) el.textContent = text;
    }
    window.showOfflineInfo = function () {
        const el = document.getElementById('offline-storage');
        if (!el) return Promise.resolve();
        if (!(navigator.storage && navigator.storage.estimate)) { paint(''); return Promise.resolve(); }
        return navigator.storage.estimate().then(e => {
            if (!e || typeof e.usage !== 'number') { paint(''); return; }
            let t = (UI.omt_storage || '').replace('{n}', fmt(e.usage));
            if (typeof e.quota === 'number' && e.quota > 0) t += ' ' + (UI.omt_storage_of || '').replace('{q}', fmt(e.quota));
            paint(t.trim());
        }).catch(() => paint(''));
    };
    // 言語パックを足したり消したりしたら、いまオフラインのタブが開いていれば数字を取り直す
    document.addEventListener('omt-changed', () => {
        if (typeof histFilter === 'string' && histFilter === 'offline') window.showOfflineInfo();
    });
})();
