// 通貨タブの折りたたみ（v1.17.14）。「単位変換」「主な通貨の一覧」の見出しを押すと開閉し、開き方を覚える。
// 保存: localStorage tl_money_fold_v1 = {unit:0, list:0}（1=開く。初めは両方閉じる）。保存できない環境でも、開閉そのものは動く。
(function () {
    'use strict';
    const KEY = 'tl_money_fold_v1';
    const DEFAULT = { unit: 0, list: 0 };
    const load = () => { try { return Object.assign({}, DEFAULT, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) { return Object.assign({}, DEFAULT); } };
    const save = (st) => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} };

    function init() {
        const groups = document.querySelectorAll('details.money-fold[data-mfold]');
        if (!groups.length) return;
        const st = load();
        groups.forEach((d) => {
            d.open = !!st[d.dataset.mfold];
            d.addEventListener('toggle', () => { const s = load(); s[d.dataset.mfold] = d.open ? 1 : 0; save(s); });
        });
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
