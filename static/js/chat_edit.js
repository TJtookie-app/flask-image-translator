// 会話の「原文を直す」（v1.15.1）: 送ったあとの原文をその場で直して、訳し直す。直したあとは、訳・読み方・保存済みの会話・履歴も新しくなる
function convEditSource(msg, els) {
    if (els.b.querySelector('.conv-edit')) return;
    const box = document.createElement('div');
    box.className = 'conv-edit space-y-1.5';
    const ta = document.createElement('textarea');
    ta.dir = 'auto'; ta.maxLength = 1000; ta.rows = 2; ta.value = msg.src; ta.lang = codeOf(msg.srcLang);
    ta.className = 'w-full rounded-xl bg-slate-950/70 text-sm text-slate-100 border border-slate-600 p-2 focus:outline-none focus:border-indigo-500';
    const row = document.createElement('div');
    row.className = 'flex justify-end gap-2';
    const btn = (label, cls) => {
        const x = document.createElement('button');
        x.type = 'button'; x.textContent = label;
        x.className = 'min-h-[2.25rem] px-3 rounded-xl text-xs font-semibold ' + cls;
        return x;
    };
    const cancel = btn(UI.conv_edit_cancel, 'border border-slate-600 text-slate-200');
    const ok = btn(UI.conv_edit_ok, 'bg-indigo-600 hover:bg-indigo-500 text-white');
    const close = () => { box.remove(); els.orig.classList.remove('hidden'); };
    cancel.addEventListener('click', close);
    ok.addEventListener('click', () => {
        const text = ta.value.trim();
        close();
        if (text && text !== msg.src) convRetranslate(msg, text, els);
    });
    row.append(cancel, ok);
    box.append(ta, row);
    els.orig.classList.add('hidden');
    els.orig.after(box);
    ta.focus();
}

async function convRetranslate(msg, text, els) {
    const before = { src: msg.src, out: msg.out, pron: msg.pron };
    els.orig.textContent = text;
    els.trans.textContent = '…'; els.trans.classList.remove('text-red-300');
    const list = loadChat(), idx = list.findIndex(m => m.id === msg.id);
    const context = list.slice(0, idx < 0 ? list.length : idx).filter(m => m.out).slice(-6).map(m => ({ speaker: m.side, text: m.src }));
    try {
        const data = await convTranslate(text, msg.srcLang, msg.tgt, context);
        msg.src = text; msg.out = data.translation; msg.pron = data.pronunciation || '';
        if (idx >= 0) { Object.assign(list[idx], { src: msg.src, out: msg.out, pron: msg.pron }); saveChat(list); }
        els.trans.textContent = msg.out;
        els.pron.textContent = msg.pron; els.pron.classList.toggle('hidden', !msg.pron);
        els.refresh();
        addHistory({ mode: 'conversation', src: msg.src, out: msg.out, srcLang: msg.srcLang, tgt: msg.tgt, tcode: msg.tcode });
        if ($('conv-auto-speak').checked) speak(msg.out, msg.tcode);
        setConvStatus('');
    } catch (e) {
        els.orig.textContent = before.src; els.trans.textContent = before.out;                 // 失敗したら、元の原文と訳に戻す
        setConvStatus(e instanceof TypeError ? UI.err_network : (e.message || UI.err_failed));
    } finally {
        if (typeof refreshQuota === 'function') refreshQuota();
    }
}

// 1件だけ消す（送信取り消し）。保存してある会話から外してゴミ箱に入れ、「元に戻す」で元の位置に戻る。履歴（訳した記録）は消さない
function convDeleteOne(msg, wrap) {
    const list = loadChat(), m = list.find(x => x.id === msg.id);
    let tid = null;
    if (m) { tid = trashAdd('chat', [m]); saveChat(list.filter(x => x.id !== msg.id)); }
    wrap.remove();
    $('conv-empty').classList.toggle('hidden', !!$('conv-log').children.length);
    refreshConvButtons();
    if (tid) undoToast(tid);
}
