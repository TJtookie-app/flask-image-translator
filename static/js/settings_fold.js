// 設定画面の折りたたみ（v1.17.7）。「翻訳」「表示」「データ」の見出しを押すと開閉し、開き方を覚える。
// 保存: localStorage tl_set_fold_v1 = {translate:1, display:0, data:0}（1=開く）。保存できない環境でも、開閉そのものは動く。
(function () {
    'use strict';
    const KEY = 'tl_set_fold_v1';
    const DEFAULT = { translate: 1, display: 0, data: 0 };   // 初めは「翻訳」だけ開く（いちばんよく使うため）
    const load = () => { try { return Object.assign({}, DEFAULT, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) { return Object.assign({}, DEFAULT); } };
    const save = (st) => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} };

    function init() {
        const groups = document.querySelectorAll('details.set-group[data-fold]');
        if (!groups.length) return;
        const st = load();
        groups.forEach((d) => {
            d.open = !!st[d.dataset.fold];
            d.addEventListener('toggle', () => { const s = load(); s[d.dataset.fold] = d.open ? 1 : 0; save(s); });
        });
        // 「データ」の中の案内（バックアップのお願い・ホーム画面に追加）が出たときは、見落とさないよう開く
        const data = document.querySelector('details.set-group[data-fold="data"]');
        const watch = (id) => {
            const el = document.getElementById(id);
            if (!el || !data) return;
            const check = () => { if (!el.classList.contains('hidden')) data.open = true; };
            new MutationObserver(check).observe(el, { attributes: true, attributeFilter: ['class'] });
            check();
        };
        ['data-remind', 'install-box'].forEach(watch);
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
