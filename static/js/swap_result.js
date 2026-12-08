// 結果が出ているとき、言語バーの「⇄」で入力と結果を、通信なしで入れ替える（v1.17.19）。
// 入れ替えのとき、いまの入力・結果・言語をフォームに足してサーバーへ送る（サーバーは AI を呼ばず、そのまま並べ替えて返す）。
// 結果がないとき・入力を書き換えたあと・合わないときは、従来どおり言語だけ入れ替わる。
(function () {
    const form = document.getElementById('swap-lang-container');
    if (!form) return;
    form.addEventListener('submit', () => {
        try {
            const tab = document.getElementById('tab-text');
            const out = document.getElementById('resultText-text');
            const ta = document.querySelector('#tab-text textarea[name=direct_text]');
            if (!form.dataset.instant || !tab || tab.classList.contains('hidden') || !out || !ta) return;
            if (typeof RESULT === 'undefined' || !RESULT || RESULT.mode !== 'text' || !RESULT.srcLang || !RESULT.tgt) return;
            const src = String(RESULT.src || '').trim(), res = out.innerText.trim();
            if (!src || !res || ta.value.trim() !== src) return;
            form.action = form.dataset.instant;
            [['src', src], ['out', res], ['src_lang', RESULT.srcLang], ['tgt', RESULT.tgt]].forEach(([k, v]) => {
                const i = document.createElement('input');
                i.type = 'hidden'; i.name = k; i.value = v;
                form.appendChild(i);
            });
        } catch (e) {}
    });
    // 入れ替わった直後の画面: 入力は下から、結果は上から、すっと入れ替わる
    document.addEventListener('DOMContentLoaded', () => {
        if (typeof SWAPPED === 'undefined' || !SWAPPED) return;
        const ta = document.querySelector('#tab-text textarea[name=direct_text]');
        const card = document.querySelector('#tab-text .rc-box:not(#local-result)');
        if (ta) ta.classList.add('swap-in-up');
        if (card) card.classList.add('swap-in-down');
    });
})();
