// 逆翻訳で確認（v1.17.0）: 出た訳を、もとの言語に戻して見せる。意味がずれていないか確かめる（相手に伝わる文か）
async function backTranslate(mode, btn) {
    const box = $('back-' + mode), el = $('resultText-' + mode);
    if (!box || !el || typeof RESULT === 'undefined' || !RESULT) return;
    const text = el.innerText.trim();
    if (!text) return;
    const to = (RESULT.srcLang && typeof langByName === 'function' && langByName(RESULT.srcLang)) ? RESULT.srcLang : UI_LANG;
    box.classList.remove('hidden');
    box.textContent = UI.back_loading;
    if (btn) btn.disabled = true;
    try {
        const r = await fetch('/api/translate-text', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text, source: RESULT.tgt, target: to, formality: 'literal', pron: false }),
        });
        let data = {};
        try { data = await r.json(); } catch (e) {}
        if (!r.ok || !data.translation) throw new Error(data.error || UI.err_failed);
        const head = document.createElement('p');
        head.className = 'text-xs text-indigo-300 mb-1';
        head.textContent = UI.back_title;
        const body = document.createElement('div');
        body.textContent = data.translation;
        box.replaceChildren(head, body);
    } catch (e) {
        box.textContent = e.message || UI.err_failed;
    } finally {
        if (btn) btn.disabled = false;
    }
}
