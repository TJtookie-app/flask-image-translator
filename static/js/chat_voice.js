// 会話タブのマイク（音声入力）。chat.js から分けた（v1.15.1）
let convRec = null;
function convListen() {
    unlockTTS();
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { setConvStatus(UI.err_no_speech_api); return; }
    if (convRec) { convRec.stop(); return; }

    const side = speaker;
    const icon = $('conv-mic').querySelector('i');
    const rec = new SR();
    rec.lang = codeOf(convLangs[side]);
    rec.continuous = false;
    rec.interimResults = true;
    let transcript = '';

    rec.onstart = () => { icon.className = 'fa-solid fa-square text-red-400 animate-pulse'; setConvStatus(UI.voice_listening); };
    rec.onresult = (ev) => {
        transcript = '';
        for (let i = 0; i < ev.results.length; i++) transcript += ev.results[i][0].transcript;
        setConvStatus(transcript);
    };
    rec.onerror = (ev) => { setConvStatus(UI.err_no_speech + (ev.error && ev.error !== 'no-speech' ? ' (' + ev.error + ')' : '')); };
    rec.onend = () => {
        convRec = null;
        icon.className = 'fa-solid fa-microphone';
        if (transcript.trim()) {
            setConvStatus('');
            converse(side, transcript.trim());
            afterSend(side);
        }
    };
    convRec = rec;
    try { rec.start(); } catch (e) { convRec = null; icon.className = 'fa-solid fa-microphone'; }
}
