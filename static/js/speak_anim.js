// 読み上げ中、押したスピーカーのマークが動く（v1.17.20）。終わる・止める・失敗したら止まる。
// speechSynthesis.speak をつないで、読み上げの開始・終了を拾う（media.js は変えない）。
(function () {
    if (!('speechSynthesis' in window)) return;
    let lastBtn = null, lastAt = 0;
    document.addEventListener('pointerdown', e => {
        const b = e.target.closest && e.target.closest('button');
        lastBtn = (b && b.querySelector('.fa-volume-high')) ? b : null; lastAt = Date.now();
    }, true);
    function clear() { document.querySelectorAll('.is-speaking').forEach(b => b.classList.remove('is-speaking')); }
    try {
        const ss = window.speechSynthesis, speak0 = ss.speak.bind(ss), cancel0 = ss.cancel.bind(ss);
        ss.speak = function (u) {
            try {
                const btn = (u && u.volume !== 0 && lastBtn && Date.now() - lastAt < 1500) ? lastBtn : null;
                if (btn) {
                    btn.classList.add('is-speaking');
                    const off = () => btn.classList.remove('is-speaking');
                    const e0 = u.onend, r0 = u.onerror;
                    u.onend = function () { off(); if (e0) e0.apply(this, arguments); };
                    u.onerror = function () { off(); if (r0) r0.apply(this, arguments); };
                    setTimeout(off, 90000);       // 終わりの通知が来なかったときの保険
                }
            } catch (e) {}
            return speak0(u);
        };
        ss.cancel = function () { clear(); return cancel0(); };
    } catch (e) {}
})();
