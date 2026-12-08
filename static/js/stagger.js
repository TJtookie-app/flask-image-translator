// 一覧（履歴・フレーズ集・単語帳・用語集・ゴミ箱・通貨）を、タブ／見出しを開いたときだけ、1件ずつ少しずらして出す（v1.17.20）。
// 画面を開いた直後の約0.7秒だけ印（data-stg）を付ける。削除や並べ替えなどの、あとからの更新では動かさない。
// 動きを減らす設定のときは何もしない（CSS 側でも止まる）。
(function () {
    const SEL = '#history-list, #phrase-list, #study-list, #glossary-list, #trash-list, #money-list';
    let timer = null;
    function run() {
        try {
            if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
            document.querySelectorAll(SEL).forEach(el => el.setAttribute('data-stg', ''));
            clearTimeout(timer);
            timer = setTimeout(() => document.querySelectorAll('[data-stg]').forEach(el => el.removeAttribute('data-stg')), 700);
        } catch (e) {}
    }
    ['switchTab', 'setHistFilter'].forEach(name => {
        const orig = window[name];
        if (typeof orig !== 'function') return;
        window[name] = function () { run(); return orig.apply(this, arguments); };
    });
})();
