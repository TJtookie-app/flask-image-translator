// タブ切り替え制御
function switchTab(tabName) {
    document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
    const tab = $('tab-' + tabName);
    if (tab) tab.classList.remove('hidden');

    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.classList.remove('text-indigo-400', 'bg-indigo-950/40');
        btn.classList.add('text-slate-400');
    });
    const active = $('nav-' + tabName);
    if (active) {
        active.classList.remove('text-slate-400');
        active.classList.add('text-indigo-400', 'bg-indigo-950/40');
    }

    const ownLang = (tabName === 'conversation' || tabName === 'history' || tabName === 'money');
    $('language-bar-wrapper').classList.toggle('hidden', ownLang);

    const needsSource = (tabName === 'text' || tabName === 'voice');
    $('source-lang-container').classList.toggle('hidden', !needsSource);
    $('swap-lang-container').classList.toggle('hidden', !needsSource);
    $('target-lang-container').classList.toggle('max-w-xs', !needsSource);
    $('target-lang-container').classList.toggle('mx-auto', !needsSource);
    $('target-lang-label').textContent = needsSource ? UI.target_label : UI.target_label_short;

    if (tabName === 'history') renderHistory();
    if (tabName === 'money' && typeof initMoney === 'function') initMoney();
}

function setFavIcons(isFav) {
    document.querySelectorAll('.fav-btn i').forEach(i => {
        i.className = isFav ? 'fa-solid fa-star text-yellow-400' : 'fa-regular fa-star';
    });
}

function toggleFavCurrent() {
    if (!currentEntryId) return;
    const e = updateHistory(currentEntryId, x => { x.fav = !x.fav; });
    if (e) setFavIcons(e.fav);
}

function explainResult(mode) {
    if (!RESULT) return;
    // 外国語の文を読むときは原文を、自分の言語で入力したときは、相手に言う訳文のほうを解説する
    const reading = RESULT.srcLang && RESULT.srcLang !== UI_LANG;
    if (reading || !RESULT.out) explainText(RESULT.src || RESULT.out, RESULT.srcLang, $('explain-' + mode));
    else explainText(RESULT.out, RESULT.tgt, $('explain-' + mode));
}

function editResult(elementId) {
    const el = $(elementId);
    if (!el || !RESULT) return;
    const v = prompt(UI.edit_prompt, el.innerText);
    if (v === null) return;
    const nv = v.trim();
    if (!nv || nv === RESULT.out) return;
    el.textContent = nv;
    RESULT.out = nv;
    if (currentEntryId) updateHistory(currentEntryId, x => { x.out = nv; });
    learnCorrection(RESULT.src, nv, RESULT.tgt);
}

async function copyResult(elementId, btn) {
    const el = $(elementId);
    if (!el) return;
    try {
        await navigator.clipboard.writeText(el.innerText);
        const icon = btn.querySelector('i');
        icon.className = 'fa-solid fa-check text-emerald-400';
        setTimeout(() => icon.className = 'fa-solid fa-copy', 1500);
    } catch (e) {}
}

// 初期化処理
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('form.tx-form').forEach(form => {
        form.addEventListener('submit', () => {
            const g = form.querySelector('input[name=glossary]');
            if (g) {
                const ta = form.querySelector('textarea');
                g.value = JSON.stringify(relevantGlossary(ta ? ta.value : '', TARGET_LANG));
            }
            const st = loadSettings();
            const f = form.querySelector('input[name=formality]'), pr = form.querySelector('input[name=pron]');
            if (f) f.value = st.formality;
            if (pr) pr.value = st.pron ? '1' : '0';
            form.querySelectorAll('button[type=submit]').forEach(b => { b.disabled = true; b.classList.add('opacity-60', 'is-busy'); });
            const label = form.querySelector('button[type=submit] .btn-label');
            if (label) {
                if (!label.dataset.label) label.dataset.label = label.textContent;
                label.textContent = UI.translating;
            }
            startWaitNotice(form);
        });
    });

    if (RESULT && RESULT.out) {
        currentEntryId = addHistory(RESULT);
        const saved = loadHistory().find(x => x.id === currentEntryId);
        setFavIcons(!!(saved && saved.fav));
    }

    populateLangSelect($('gl-to'), TARGET_LANG);

    $('conv-auto-speak').checked = !!chatPrefs.speak;
    $('conv-auto-switch').checked = !!chatPrefs.autoSwitch;
    $('conv-auto-reset').checked = !!chatPrefs.reset;
    ['conv-auto-speak', 'conv-auto-switch', 'conv-auto-reset'].forEach(id => $(id).addEventListener('change', () => {
        chatPrefs = Object.assign(chatPrefs, { speak: $('conv-auto-speak').checked, autoSwitch: $('conv-auto-switch').checked, reset: $('conv-auto-reset').checked });
        try { localStorage.setItem(PREFKEY, JSON.stringify(chatPrefs)); } catch (e) {}
    }));

    ['A', 'B'].forEach(side => {
        const sel = $('conv-lang-' + side);
        populateLangSelect(sel, convLangs[side]);
        sel.addEventListener('change', () => {
            convLangs[side] = sel.value;
            try { localStorage.setItem(CKEY, JSON.stringify(convLangs)); } catch (e) {}
            checkChatSame();
            if (side === speaker) setSpeaker(speaker);
        });
    });

    // 「アプリを開き直したら会話を消す」: 開き直し（新しい起動）のときだけ。画面の読み込み直しでは消さない。消した会話はゴミ箱に入る（30日）
    let freshStart = true;
    try { freshStart = !sessionStorage.getItem('tl_chat_session'); sessionStorage.setItem('tl_chat_session', '1'); } catch (e) {}
    if (chatPrefs.reset && freshStart && loadChat().length) { trashAdd('chat', loadChat()); saveChat([]); }
    loadChat().forEach(m => buildBubble(m));
    setSpeaker('A');
    checkChatSame();

    requestPersistence();
    switchTab(__pendingTab || INITIAL_TAB);
});

// ---- 結果カードの「…」メニュー ----
function closeResultMenus() {
    document.querySelectorAll('.rc-menu').forEach(m => m.classList.add('hidden'));
    document.querySelectorAll('.rc-more[aria-expanded=true]').forEach(b => b.setAttribute('aria-expanded', 'false'));
}

function toggleResultMenu(btn) {
    const menu = btn.parentElement.querySelector('.rc-menu');
    if (!menu) return;
    const willOpen = menu.classList.contains('hidden');
    closeResultMenus();
    if (!willOpen) return;
    menu.classList.remove('hidden', 'rc-down');
    btn.setAttribute('aria-expanded', 'true');
    // v1.17.12: 上に出すと画面の外に出るときは、まず画面を上へ送って（内容を下へ動かして）上に出す。それでも足りないときだけ下に出す
    let top = menu.getBoundingClientRect().top;
    if (top < 8) { window.scrollBy({ top: top - 12, left: 0, behavior: 'instant' }); top = menu.getBoundingClientRect().top; }
    if (top < 8) menu.classList.add('rc-down');
    const first = menu.querySelector('.rc-item');
    if (first) first.focus({ preventScroll: true });
}

document.addEventListener('click', e => {
    if (!e.target.closest || !e.target.closest('.rc-wrap')) closeResultMenus();
});
document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const open = document.querySelector('.rc-more[aria-expanded=true]');
    closeResultMenus();
    if (open) open.focus();
});

// ---- 下のバー: 文字を入力するあいだ（スマホでキーボードが出るあいだ）は隠す ----
(function () {
    const typing = (el) => !!el && (el.tagName === 'TEXTAREA' ||
        (el.tagName === 'INPUT' && /^(text|search|number|tel|email|url|password|)$/.test(el.type || '')));
    const coarse = () => !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
    const sync = () => document.body.classList.toggle('kb-open', coarse() && typing(document.activeElement));
    document.addEventListener('focusin', sync);
    document.addEventListener('focusout', () => setTimeout(sync, 80));
})();
