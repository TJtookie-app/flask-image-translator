let convLangs = Object.assign({}, DEFAULT_CONV);
try {
    const saved = JSON.parse(localStorage.getItem(CKEY) || 'null');
    if (saved && langByName(saved.A) && langByName(saved.B)) convLangs = saved;
} catch (e) {}
if (!langByName(convLangs.A)) convLangs.A = UI_LANG;
if (!langByName(convLangs.B)) convLangs.B = 'English';

let chatPrefs = { speak: true, autoSwitch: true, detect: false, cont: false };
try { Object.assign(chatPrefs, JSON.parse(localStorage.getItem(PREFKEY) || '{}')); } catch (e) {}

let speaker = 'A';
function setSpeaker(side) {
    speaker = side;
    const styles = { A: ['border-indigo-500', 'bg-indigo-950/40'], B: ['border-emerald-500', 'bg-emerald-950/30'] };
    ['A', 'B'].forEach(sd => {
        const card = $('chat-card-' + sd);
        card.classList.remove('border-indigo-500', 'bg-indigo-950/40', 'border-emerald-500', 'bg-emerald-950/30');
        card.classList.remove('border-slate-800', 'bg-slate-950/50');
        if (sd === side) card.classList.add(...styles[sd]); else card.classList.add('border-slate-800', 'bg-slate-950/50');
    });
    $('conv-input').lang = codeOf(convLangs[side]);
    $('conv-send').className = 'w-11 h-11 flex-shrink-0 text-white rounded-full flex items-center justify-center transition ' +
        (side === 'A' ? 'bg-indigo-600 hover:bg-indigo-500' : 'bg-emerald-600 hover:bg-emerald-500');
}

const setConvStatus = (t) => { $('conv-status').textContent = t || ''; };

function buildBubble(msg) {
    $('conv-empty').classList.add('hidden');
    const isA = msg.side === 'A';
    const wrap = document.createElement('div');
    wrap.className = 'flex ' + (isA ? 'justify-start' : 'justify-end');
    const b = document.createElement('div');
    b.className = 'max-w-[88%] rounded-2xl px-3 py-2 space-y-1 border ' +
        (isA ? 'bg-indigo-950/50 border-indigo-800/60' : 'bg-emerald-950/40 border-emerald-800/60');

    const head = document.createElement('div');
    head.className = 'flex items-center justify-between gap-2 text-xs text-slate-400';
    const who = document.createElement('span');
    who.textContent = (isA ? UI.conv_person_a : UI.conv_person_b) + ' · ' + ((langByName(msg.srcLang) || {}).native || msg.srcLang);
    // 「原文を直す」は、原文のすぐ上（訳を直す鉛筆とは別）。訳が出てから使える
    const editSrc = document.createElement('button');
    editSrc.type = 'button'; editSrc.title = UI.conv_edit_src; editSrc.setAttribute('aria-label', UI.conv_edit_src);
    editSrc.className = 'conv-edit-src min-h-[2rem] px-2 rounded-lg text-xs text-slate-300 hover:bg-slate-800' + (msg.out ? '' : ' hidden');
    const editIcon = document.createElement('i'); editIcon.className = 'fa-solid fa-pen-to-square';
    editSrc.append(editIcon, ' ' + UI.conv_edit_short);
    editSrc.addEventListener('click', () => convEditSource(msg, { b, orig, trans, pron, refresh: addActions }));
    const delBtn = document.createElement('button');                       // この1件だけを消す（送信取り消し）。ゴミ箱に入り、「元に戻す」で戻せる
    delBtn.type = 'button'; delBtn.title = UI.conv_delete_one; delBtn.setAttribute('aria-label', UI.conv_delete_one);
    delBtn.className = 'conv-del-one min-h-[2rem] min-w-[2rem] rounded-lg text-xs text-slate-400 hover:bg-slate-800 hover:text-red-300' + (msg.out ? '' : ' hidden');
    const delIcon = document.createElement('i'); delIcon.className = 'fa-solid fa-trash-can'; delBtn.appendChild(delIcon);
    delBtn.addEventListener('click', () => convDeleteOne(msg, wrap));
    const tools = document.createElement('span'); tools.className = 'flex items-center'; tools.append(editSrc, delBtn);
    if (msg.auto && typeof convFlipBtn === 'function') tools.prepend(convFlipBtn(msg, wrap));   // 自動判定した吹き出しだけ、話者を入れ替えて直せる（chat_auto.js）
    head.append(who, tools);

    const orig = document.createElement('div');
    orig.dir = 'auto';
    orig.className = 'text-sm text-slate-100 whitespace-pre-wrap break-words';
    orig.textContent = msg.src;

    const trans = document.createElement('div');
    trans.dir = 'auto';
    trans.className = 'text-sm font-medium whitespace-pre-wrap break-words border-t border-slate-700/60 pt-1 ' +
        (isA ? 'text-indigo-200' : 'text-emerald-200');
    trans.textContent = msg.out || '…';

    const pron = document.createElement('div');
    pron.dir = 'auto';
    pron.className = 'text-xs text-slate-400 whitespace-pre-wrap break-words' + (msg.pron ? '' : ' hidden');
    pron.textContent = msg.pron || '';

    const actions = document.createElement('div');
    actions.className = 'flex justify-end gap-1';
    const note = document.createElement('div');
    note.dir = 'auto';
    note.className = 'hidden text-xs text-amber-200 bg-amber-950/30 border border-amber-900/50 rounded-xl p-2 whitespace-pre-wrap leading-relaxed';

    function addActions() {
        actions.replaceChildren(
            iconBtn('fa-solid fa-volume-high', UI.speak, () => speak(msg.out, msg.tcode)),
            iconBtn('fa-regular fa-bookmark', UI.vocab_save, (ev) => saveVocabEntry(
                { src: msg.src, out: msg.out, srcLang: msg.srcLang, tgt: msg.tgt, tcode: msg.tcode, pron: msg.pron }, ev.currentTarget)),
            iconBtn('fa-solid fa-expand', UI.big_show, () => showBig(msg.out, msg.pron, 'auto')),
            iconBtn('fa-solid fa-pen', UI.edit_translation, () => {
                const v = prompt(UI.edit_prompt, msg.out);
                if (v === null) return;
                const nv = v.trim();
                if (!nv || nv === msg.out) return;
                msg.out = nv;
                trans.textContent = nv;
                const list = loadChat();
                const m = list.find(x => x.id === msg.id);
                if (m) { m.out = nv; saveChat(list); }
                learnCorrection(msg.src, nv, msg.tgt);
            }),
            iconBtn('fa-solid fa-lightbulb', UI.explain, () => explainText(msg.src, msg.srcLang, note)),
        );
    }
    if (msg.out) addActions();

    b.append(head, orig, trans, pron, actions, note);
    wrap.appendChild(b);
    const log = $('conv-log');
    log.appendChild(wrap);
    refreshConvButtons();
    log.scrollTop = log.scrollHeight;
    return {
        done() { editSrc.classList.remove('hidden'); delBtn.classList.remove('hidden'); trans.textContent = msg.out; pron.textContent = msg.pron || ''; pron.classList.toggle('hidden', !msg.pron); addActions(); log.scrollTop = log.scrollHeight; },
        fail(text) { trans.textContent = text; trans.classList.add('text-red-300'); },
        remove() { wrap.remove(); if (!log.children.length) $('conv-empty').classList.remove('hidden'); refreshConvButtons(); },
    };
}

// 会話の1文を訳してもらう（converse と、原文を直したときの訳し直しで共通）。失敗は Error を投げる
async function convTranslate(text, src, tgt, context) {
    const r = await fetch('/api/translate-text', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, source: src, target: tgt, context, glossary: relevantGlossary(text, tgt), formality: loadSettings().formality, pron: loadSettings().pron }),
    });
    let data = {};
    try { data = await r.json(); } catch (e) {}
    if (!r.ok || !data.translation) throw new Error(data.error || UI.err_failed);
    return data;
}

async function converse(side, text) {
    const other = side === 'A' ? 'B' : 'A';
    const src = convLangs[side], tgt = convLangs[other];
    const msg = { id: uid(), side, src: text, srcLang: src, tgt, tcode: codeOf(tgt), out: '', ts: Date.now() };
    const context = loadChat().filter(m => m.out).slice(-6).map(m => ({ speaker: m.side, text: m.src }));
    const bubble = buildBubble(msg);
    try {
        const data = await convTranslate(text, src, tgt, context);
        msg.out = data.translation;
        msg.pron = data.pronunciation || '';
        bubble.done();
        const list = loadChat();
        list.push(msg);
        saveChat(list);
        refreshConvButtons();
        addHistory({ mode: 'conversation', src: text, out: msg.out, srcLang: src, tgt, tcode: msg.tcode });
        if ($('conv-auto-speak').checked) { if (convSession) await speakAndWait(msg.out, msg.tcode); else speak(msg.out, msg.tcode); }
        return true;
    } catch (e) {
        bubble.fail(e instanceof TypeError ? UI.err_network : (e.message || UI.err_failed));
        if (!$('conv-input').value) $('conv-input').value = text;
        return false;
    } finally {
        if (typeof refreshQuota === 'function') refreshQuota();   // 今日の残り回数を更新
    }
}

function afterSend(side) {
    if (!$('conv-auto-switch').checked) return;
    const other = side === 'A' ? 'B' : 'A';
    setSpeaker(other);
    setConvStatus(UI.chat_next + ': ' + (other === 'A' ? UI.conv_person_a : UI.conv_person_b));
}

function convSend(ev) {
    ev.preventDefault();
    unlockTTS();
    const input = $('conv-input');
    const text = input.value.trim();
    if (!text) return false;
    const side = speaker;
    input.value = '';
    if (convUseAuto()) { converseAuto(side, text); return false; }   // 自動判定 ON: 言語から話者を決める（chat_auto.js）
    converse(side, text);
    afterSend(side);
    return false;
}

function clearConversation() {
    const tid = trashAdd('chat', loadChat());
    saveChat([]);
    $('conv-log').replaceChildren();
    $('conv-empty').classList.remove('hidden');
    setConvStatus('');
    refreshConvButtons();
    undoToast(tid);
}

// 2人の言語が同じなら警告を出す
function checkChatSame() {
    $('conv-warn').classList.toggle('hidden', convLangs.A !== convLangs.B);
}

// 「会話をリセット」は、会話があるときだけ押せる
function refreshConvButtons() {
    const b = $('conv-reset');
    if (b) b.disabled = !$('conv-log').children.length;
}
