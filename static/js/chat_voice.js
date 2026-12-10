// 会話タブのマイク（音声入力）と連続会話。chat.js から分けた（v1.15.1）
// 連続会話（v1.17.25）: 話す → 訳す → 読み上げ → また聞く、を、止めるまで繰り返す。マイクをもう一度押す・声が続けて聞こえない・30回・画面を離れる、で止まる
// iPhone は、音声認識を自動で始め直すのを止めることがある。そのときは止めて、マイクを押すよう案内する
let convRec = null, convSession = false, convSilent = 0, convTurns = 0, convLock = null;
const CONV_MAX_TURNS = 30, CONV_MAX_SILENT = 2;

function convMicIcon(on) {
    const i = $('conv-mic').querySelector('i');
    i.className = on ? 'fa-solid fa-square text-red-400 animate-pulse' : 'fa-solid fa-microphone';
}

function convEnd(msg) {
    convSession = false;
    if (convRec) { try { convRec.stop(); } catch (e) {} }
    convMicIcon(false);
    try { if (convLock) convLock.release(); } catch (e) {}
    convLock = null;
    setConvStatus(msg || '');
}

function convListen() {
    unlockTTS();
    if (convSession) { convEnd(UI.conv_cont_ended); return; }
    if (convRec) { convRec.stop(); return; }
    if (chatPrefs.cont) {
        convSession = true; convSilent = 0; convTurns = 0;
        try { if (navigator.wakeLock) navigator.wakeLock.request('screen').then(l => { convLock = l; if (!convSession) l.release(); }).catch(() => {}); } catch (e) {}
    }
    convListenOnce();
}

// 聞き取った文を訳す。自動判定が ON なら言語から話者を決める。訳せたかを返す
async function convSubmit(side, text) {
    if (convUseAuto()) return converseAuto(side, text);
    const p = converse(side, text);
    afterSend(side);
    return p;
}

const convStartLater = () => setTimeout(() => { if (convSession && !convRec) convListenOnce(); }, 350);

function convListenOnce() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { convEnd(UI.err_no_speech_api); return; }
    const side = speaker;
    const rec = new SR();
    rec.lang = codeOf(convLangs[side]);
    rec.continuous = false;
    rec.interimResults = true;
    let transcript = '', failed = '';

    rec.onstart = () => {
        convMicIcon(true);
        setConvStatus((convSession ? UI.conv_cont_live + ' · ' : '') + UI.voice_listening + ' (' + ((langByName(convLangs[side]) || {}).native || convLangs[side]) + ')');
    };
    rec.onresult = (ev) => {
        transcript = '';
        for (let i = 0; i < ev.results.length; i++) transcript += ev.results[i][0].transcript;
        setConvStatus(transcript);
    };
    rec.onerror = (ev) => {
        failed = ev.error || 'error';
        if (!convSession || failed !== 'no-speech') setConvStatus(UI.err_no_speech + (failed !== 'no-speech' ? ' (' + failed + ')' : ''));
    };
    rec.onend = async () => {
        convRec = null;
        convMicIcon(convSession);
        const text = transcript.trim();
        if (!convSession) { if (text) { setConvStatus(''); await convSubmit(side, text); } return; }
        if (['not-allowed', 'service-not-allowed', 'audio-capture'].includes(failed)) { convEnd(UI.conv_cont_blocked); return; }
        if (failed === 'language-not-supported') { convEnd(UI.voice_lang_unsupported); return; }
        if (!text) {
            if (++convSilent >= CONV_MAX_SILENT) convEnd(UI.conv_cont_silent); else convStartLater();
            return;
        }
        convSilent = 0;
        setConvStatus('');
        const ok = await convSubmit(side, text);
        if (!convSession) return;
        if (!ok) convEnd(UI.conv_cont_error);
        else if (++convTurns >= CONV_MAX_TURNS) convEnd(UI.conv_cont_limit);
        else convStartLater();
    };
    convRec = rec;
    try { rec.start(); } catch (e) { convRec = null; convMicIcon(false); if (convSession) convEnd(UI.conv_cont_blocked); }
}
