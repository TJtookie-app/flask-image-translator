// 操作の手ごたえ（v1.7.3）: コピー・お気に入り・録音の開始で、端末が対応していれば、ごく短く振動する（iPhone の Safari は未対応なので何も起きない）。
// 動きを減らす設定のときは振動しない。
function haptic(ms) {
    try {
        if (!navigator.vibrate) return;
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        navigator.vibrate(ms || 12);
    } catch (e) {}
}

(function () {
    if (typeof copyResult === 'function') {
        const orig = copyResult;
        copyResult = function () { haptic(12); return orig.apply(this, arguments); };
    }
    if (typeof toggleFavCurrent === 'function') {
        const orig = toggleFavCurrent;
        toggleFavCurrent = function () { haptic(16); return orig.apply(this, arguments); };
    }
    if (typeof toggleVoiceRecording === 'function') {
        const orig = toggleVoiceRecording;
        toggleVoiceRecording = function () { haptic(20); return orig.apply(this, arguments); };
    }
})();

// v1.17.18: ボタンを押した場所から、光の波紋が広がる（動きを減らす設定のときは出さない）
document.addEventListener('pointerdown', function (e) {
    try {
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        const b = e.target.closest && e.target.closest('.tx-form button[type=submit], .rc-btn');
        if (!b || b.disabled) return;
        const r = b.getBoundingClientRect(), d = Math.max(r.width, r.height) * 2;
        const s = document.createElement('span');
        s.className = 'tl-rip';
        s.style.cssText = 'width:' + d + 'px;height:' + d + 'px;left:' + (e.clientX - r.left - d / 2) + 'px;top:' + (e.clientY - r.top - d / 2) + 'px';
        b.appendChild(s);
        s.addEventListener('animationend', function () { s.remove(); });
        setTimeout(function () { s.remove(); }, 900);
    } catch (err) {}
}, { passive: true });
