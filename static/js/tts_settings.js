// 読み上げの声（v1.17.24）: 設定で、いまの翻訳先の言語の声を選び、試し聞きする。速さは設定の3つのボタン（settings.js が保存、media.js の speak が使う）
// 声は端末の speechSynthesis から（通信なし）。iPhone は声の一覧が遅れて届くので、voiceschanged も待つ。選んだ声は言語ごと（'ja' など）に保存する
(function () {
    const box = document.getElementById('tts-settings');
    if (!box) return;
    if (!('speechSynthesis' in window)) { box.classList.add('hidden'); return; }
    const sel = document.getElementById('set-voice'), test = document.getElementById('tts-test'), note = document.getElementById('tts-note');
    const label = document.getElementById('tts-voice-label'), vbox = document.getElementById('tts-voice-box');
    const code = () => codeOf(TARGET_LANG);
    const pre = () => ttsNorm(code()).split('-')[0];
    const nativeName = () => ((langByName(TARGET_LANG) || {}).native) || TARGET_LANG;
    const good = (v) => /premium|enhanced|拡張|プレミアム|siri/i.test(v.name + ' ' + v.voiceURI);

    function fill() {
        const p = pre();
        const list = speechSynthesis.getVoices().filter(v => ttsNorm(v.lang).split('-')[0] === p);
        label.textContent = (UI.set_tts_voice || '').replace('{lang}', nativeName());
        sel.replaceChildren();
        note.classList.toggle('hidden', list.length > 0);
        sel.classList.toggle('hidden', !list.length);
        test.classList.toggle('hidden', !list.length);
        if (!list.length) return;
        const auto = document.createElement('option'); auto.value = ''; auto.textContent = UI.tts_auto;
        sel.appendChild(auto);
        list.sort((a, b) => (good(b) - good(a)) || a.name.localeCompare(b.name)).forEach(v => {
            const o = document.createElement('option');
            o.value = v.voiceURI; o.textContent = (good(v) ? '★ ' : '') + v.name + (v.lang ? ' (' + v.lang + ')' : '');
            sel.appendChild(o);
        });
        const saved = (loadSettings().voices || {})[p] || '';
        sel.value = list.some(v => v.voiceURI === saved) ? saved : '';
    }

    sel.addEventListener('change', () => {
        const st = loadSettings();
        if (sel.value) st.voices[pre()] = sel.value; else delete st.voices[pre()];
        saveSettings(st);
        speak(nativeName(), code());      // 選んだらすぐ聞こえる
    });
    test.addEventListener('click', () => { unlockTTS(); speak(nativeName(), code()); });
    // 速さのボタンを押したときも、その速さで聞こえる（iPhone は、押した操作の中で鳴らさないと止められるので、遅らせず、押した速さをそのまま渡す）
    const rate = document.querySelector('[data-setting=rate]');
    if (rate) rate.addEventListener('click', e => { const b = e.target.closest('button[data-v]'); if (b) { unlockTTS(); speak(nativeName(), code(), b.dataset.v); } });

    fill();
    if (speechSynthesis.addEventListener) speechSynthesis.addEventListener('voiceschanged', fill); else speechSynthesis.onvoiceschanged = fill;
    document.addEventListener('click', e => { if (e.target.closest('#hf-settings')) fill(); });
})();
