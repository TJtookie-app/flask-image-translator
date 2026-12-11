// 音声読み上げ (TTS)
const hasTTS = 'speechSynthesis' in window;

function unlockTTS() {
    if (!hasTTS) return;
    try { const u = new SpeechSynthesisUtterance(' '); u.volume = 0; speechSynthesis.speak(u); } catch (e) {}
}

// 読み上げの速さ（設定の「読み上げ」）。ふつう=1
const TTS_RATES = { slow: 0.75, normal: 1, fast: 1.3 };
const ttsNorm = (c) => String(c || '').toLowerCase().replace('_', '-');

// 言語 lang の声を選ぶ: 設定で選んだ声があればそれ、なければその言語の最初の声
function pickVoice(lang) {
    const want = ttsNorm(lang), pre = want.split('-')[0];
    const voices = speechSynthesis.getVoices();
    try {
        const saved = (loadSettings().voices || {})[pre];
        const mine = saved && voices.find(v => v.voiceURI === saved && ttsNorm(v.lang).split('-')[0] === pre);
        if (mine) return mine;
    } catch (e) {}
    return voices.find(v => ttsNorm(v.lang) === want) || voices.find(v => ttsNorm(v.lang).split('-')[0] === pre) || null;
}

// 声が無くて読み上げに失敗した言語を端末に覚える（言語選択の 🔇 に使う。iPhone は声の一覧が取れないことがあるため）
function rememberNoVoice(lang) {
    try {
        const k = 'tl_novoice_v1', p = ttsNorm(lang).split('-')[0], a = JSON.parse(localStorage.getItem(k) || '[]');
        if (p && !a.includes(p)) { a.push(p); localStorage.setItem(k, JSON.stringify(a.slice(-100))); }
    } catch (e) {}
}

function speak(text, lang, rateKey) {   // rateKey: 設定の保存より先に試し聞きするときの、速さ（'slow' など）
    if (!hasTTS) { alert(UI.err_tts); return; }
    if (!text) return;
    try {  // 読み上げの失敗で翻訳結果の表示が壊れないようにする
        speechSynthesis.cancel();
        const u = new SpeechSynthesisUtterance(text);
        u.lang = lang || 'en-US';
        const v = pickVoice(u.lang);
        if (v) u.voice = v;
        if (typeof u.addEventListener === 'function') u.addEventListener('error', (e) => { if (e && /language|voice/.test(e.error || '')) rememberNoVoice(u.lang); });   // 失敗を覚える（読み上げそのものは止めない）
        try { u.rate = TTS_RATES[rateKey || loadSettings().rate] || 1; } catch (e) {}
        speechSynthesis.speak(u);
        return u;
    } catch (e) {}
}

// 読み上げが終わるまで待つ（連続会話で、訳の読み上げを自分で聞き取らないように）。終わりの通知が来ない端末のため、長さに応じた時間で切り上げる
function speakAndWait(text, lang) {
    return new Promise((resolve) => {
        if (!hasTTS || !text) { resolve(); return; }
        let done = false, t = null;
        const fin = () => { if (!done) { done = true; clearTimeout(t); resolve(); } };
        t = setTimeout(fin, Math.min(60000, 4000 + String(text).length * 250));
        const u = speak(text, lang);
        if (!u) { fin(); return; }
        u.addEventListener('end', fin); u.addEventListener('error', fin);
    });
}

function speakResult(elementId) {
    const el = $(elementId);
    if (el) speak(el.innerText, RESULT && RESULT.tcode);
}

// 音声入力
let recognition = null;
let isRecording = false;

function toggleVoiceRecording() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    const status = $('voice-status');
    if (!SR) { status.textContent = UI.err_no_speech_api; return; }
    if (navigator.onLine === false && !isRecording) { status.textContent = UI.voice_offline; return; }   // 圏外: 音声認識は通信が必要。キーボードのマイクを案内する
    if (isRecording && recognition) { recognition.stop(); return; }

    recognition = new SR();
    recognition.lang = SOURCE_CODE || navigator.language || 'en-US';
    recognition.continuous = false;
    recognition.interimResults = true;
    let transcript = '';

    recognition.onstart = () => {
        isRecording = true;
        $('mic-icon').className = 'fa-solid fa-square text-red-400 animate-pulse';
        status.textContent = UI.voice_listening;
    };
    recognition.onresult = (event) => {
        transcript = '';
        for (let i = 0; i < event.results.length; i++) transcript += event.results[i][0].transcript;
        $('voice_text').value = transcript;
        $('voice-form').classList.remove('hidden');
    };
    recognition.onerror = (event) => {
        if (event.error === 'network') { status.textContent = UI.voice_offline; return; }
        if (event.error === 'language-not-supported') { status.textContent = UI.voice_lang_unsupported; return; }   // この端末にその言語の音声入力が無い（新しい言語で起こりうる）
        status.textContent = (event.error === 'no-speech') ? UI.err_no_speech : (UI.err_no_speech + ' (' + event.error + ')');
    };
    recognition.onend = () => {
        isRecording = false;
        $('mic-icon').className = 'fa-solid fa-microphone';
        if (transcript.trim()) {
            $('voice-form').requestSubmit();
        } else if (status.textContent === UI.voice_listening) {
            status.textContent = UI.err_no_speech;
        }
    };
    recognition.start();
}
