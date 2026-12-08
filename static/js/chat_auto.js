// 会話の自動判定と連続会話のスイッチ（v1.17.25）
// 自動判定 ON: 話した（打った）言語から、話者 A と B のどちらかを AI に判定させて、もう一方へ訳す（1回の呼び出し）。OFF なら、今までどおり手動（話者を選ぶ）
// 連続会話 ON: マイクを押すと、聞く → 訳す → 読み上げ → また聞く、を繰り返す（chat_voice.js）
const convUseAuto = () => !!chatPrefs.detect && convLangs.A !== convLangs.B;

(function () {
    const sw = { detect: $('conv-detect'), cont: $('conv-cont') }, note = $('conv-mode-note');
    if (!sw.detect || !sw.cont) return;
    const save = () => { try { localStorage.setItem(PREFKEY, JSON.stringify(chatPrefs)); } catch (e) {} };

    function refresh() {
        [['detect', sw.detect], ['cont', sw.cont]].forEach(([k, b]) => {
            b.setAttribute('aria-checked', chatPrefs[k] ? 'true' : 'false');
            b.querySelector('.conv-sw-state').textContent = chatPrefs[k] ? UI.conv_on : UI.conv_off;
        });
        const t = [chatPrefs.detect ? UI.conv_detect_note : '', chatPrefs.cont ? UI.conv_cont_note : ''].filter(Boolean).join('\n');
        note.textContent = t; note.classList.toggle('hidden', !t);
    }
    function toggle(k) {
        chatPrefs[k] = !chatPrefs[k];
        if (k === 'cont') {
            if (!chatPrefs.cont && convSession) convEnd('');
            if (chatPrefs.cont && !chatPrefs.speak) {     // 連続会話では、訳を読み上げないと相手に伝わらない
                chatPrefs.speak = true; $('conv-auto-speak').checked = true;
            }
        }
        save(); refresh();
    }
    sw.detect.addEventListener('click', () => toggle('detect'));
    sw.cont.addEventListener('click', () => toggle('cont'));
    refresh();

    // 画面を離れたら、連続会話を止める（裏で聞き続けないように）
    document.addEventListener('visibilitychange', () => { if (document.hidden && convSession) convEnd(UI.conv_cont_ended); });
    // app.js が switchTab を定義したあと（DOMContentLoaded）に包む
    document.addEventListener('DOMContentLoaded', () => {
        const st0 = window.switchTab;
        if (typeof st0 === 'function') window.switchTab = function (name) { if (name !== 'conversation' && convSession) convEnd(UI.conv_cont_ended); return st0.apply(this, arguments); };
    });
})();

async function converseAuto(pred, text) {
    const A = convLangs.A, B = convLangs.B, st = loadSettings();
    setConvStatus(UI.conv_detecting);
    const context = loadChat().filter(m => m.out).slice(-6).map(m => ({ speaker: m.side, text: m.src }));
    try {
        const r = await fetch('/api/translate-text', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text, pair: [A, B], prefer: convLangs[pred], context, glossary: relevantGlossary(text, A).concat(relevantGlossary(text, B)), formality: st.formality, pron: st.pron }),
        });
        let data = {};
        try { data = await r.json(); } catch (e) {}
        if (!r.ok || !data.translation) throw new Error(data.error || UI.err_failed);
        const side = data.side === 'B' ? 'B' : 'A', other = side === 'A' ? 'B' : 'A';
        const msg = { id: uid(), side, src: text, srcLang: convLangs[side], tgt: convLangs[other], tcode: codeOf(convLangs[other]), out: data.translation, pron: data.pronunciation || '', ts: Date.now(), auto: true };
        buildBubble(msg);
        const list = loadChat(); list.push(msg); saveChat(list);
        refreshConvButtons();
        addHistory({ mode: 'conversation', src: text, out: msg.out, srcLang: msg.srcLang, tgt: msg.tgt, tcode: msg.tcode });
        const next = chatPrefs.autoSwitch ? other : side;
        setSpeaker(next);
        setConvStatus(chatPrefs.autoSwitch ? UI.chat_next + ': ' + (next === 'A' ? UI.conv_person_a : UI.conv_person_b) : '');
        if ($('conv-auto-speak').checked) { if (convSession) await speakAndWait(msg.out, msg.tcode); else speak(msg.out, msg.tcode); }
        return true;
    } catch (e) {
        setConvStatus(e instanceof TypeError ? UI.err_network : (e.message || UI.err_failed));
        if (!$('conv-input').value) $('conv-input').value = text;
        return false;
    } finally {
        if (typeof refreshQuota === 'function') refreshQuota();
    }
}

// 自動判定が違っていたとき: 話者を入れ替えて、同じ原文を訳し直す（吹き出しは、同じ位置で反対側に移る）
function convFlipBtn(msg, wrap) {
    const b = document.createElement('button');
    b.type = 'button'; b.title = UI.conv_flip; b.setAttribute('aria-label', UI.conv_flip);
    b.className = 'conv-flip min-h-[2rem] min-w-[2rem] rounded-lg text-xs text-slate-300 hover:bg-slate-800';
    const i = document.createElement('i'); i.className = 'fa-solid fa-right-left'; b.appendChild(i);
    b.addEventListener('click', () => convFlip(msg, wrap));
    return b;
}

async function convFlip(msg, wrap) {
    const to = msg.side === 'A' ? 'B' : 'A';
    const nm = Object.assign({}, msg, { side: to, srcLang: convLangs[to], tgt: convLangs[msg.side], tcode: codeOf(convLangs[msg.side]), out: '', pron: '', auto: true });
    const log = $('conv-log'), bubble = buildBubble(nm);
    log.insertBefore(log.lastElementChild, wrap);
    wrap.remove();
    try {
        const data = await convTranslate(nm.src, nm.srcLang, nm.tgt, []);
        nm.out = data.translation; nm.pron = data.pronunciation || '';
        bubble.done();
        const list = loadChat(), i = list.findIndex(m => m.id === nm.id);
        if (i >= 0) { list[i] = nm; saveChat(list); }
        addHistory({ mode: 'conversation', src: nm.src, out: nm.out, srcLang: nm.srcLang, tgt: nm.tgt, tcode: nm.tcode });
        if ($('conv-auto-speak').checked) speak(nm.out, nm.tcode);
    } catch (e) {
        bubble.fail(e instanceof TypeError ? UI.err_network : (e.message || UI.err_failed));
    } finally {
        if (typeof refreshQuota === 'function') refreshQuota();
    }
}
