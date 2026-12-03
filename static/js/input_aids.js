// 入力欄の補助（v1.17.2）: 「テキスト」の入力欄に、貼り付け・全消去（元に戻せる）・文字数を付ける
(function () {
    const $ = (id) => document.getElementById(id);
    const ta = document.querySelector('#tab-text textarea[name=direct_text]');
    const count = $('ia-count'), paste = $('ia-paste'), clear = $('ia-clear'), msg = $('ia-msg');
    if (!ta || !count) return;
    const MAX = parseInt(ta.getAttribute('maxlength') || '5000', 10);
    let msgTimer = null, backup = '';

    function refresh() {
        const n = ta.value.length;
        count.textContent = n.toLocaleString() + ' / ' + MAX.toLocaleString();
        count.classList.toggle('warn', n >= MAX * 0.9 && n < MAX);
        count.classList.toggle('full', n >= MAX);
        clear.classList.toggle('hidden', n === 0);
    }
    function say(text, undoFn) {
        clearTimeout(msgTimer);
        msg.replaceChildren(document.createTextNode(text));
        if (undoFn) {
            const b = document.createElement('button');
            b.type = 'button'; b.className = 'ia-undo'; b.textContent = UI.ia_undo;
            b.addEventListener('click', () => { undoFn(); msg.classList.add('hidden'); });
            msg.appendChild(b);
        }
        msg.classList.remove('hidden');
        msgTimer = setTimeout(() => msg.classList.add('hidden'), 7000);
    }

    ta.addEventListener('input', refresh);
    window.addEventListener('pageshow', refresh);

    if (navigator.clipboard && navigator.clipboard.readText) paste.classList.remove('hidden');
    paste.addEventListener('click', async () => {
        let t = '';
        try { t = await navigator.clipboard.readText(); } catch (e) { say(UI.ia_paste_fail); return; }
        if (!t) { say(UI.ia_paste_empty); return; }
        const s = ta.selectionStart == null ? ta.value.length : ta.selectionStart;
        const e = ta.selectionEnd == null ? s : ta.selectionEnd;
        const room = MAX - (ta.value.length - (e - s));
        ta.setRangeText(t.slice(0, Math.max(room, 0)), s, e, 'end');
        ta.dispatchEvent(new Event('input', { bubbles: true }));
        ta.focus();
        if (t.length > room) say(UI.ia_cut.replace('{n}', MAX.toLocaleString()));
    });
    clear.addEventListener('click', () => {
        backup = ta.value;
        ta.value = '';
        ta.dispatchEvent(new Event('input', { bubbles: true }));
        ta.focus();
        say(UI.ia_cleared, () => { ta.value = backup; ta.dispatchEvent(new Event('input', { bubbles: true })); ta.focus(); });
    });
    refresh();
})();
