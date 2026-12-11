// 言語選択の「読み上げなし」マーク（v1.17.31）: この端末（ブラウザ）の読み上げの声に無い言語に 🔇 を付ける。
// 端末ごとに違う（iPhone は最初から入っている声だけ）ので、固定の一覧ではなく、実行時に speechSynthesis.getVoices() で調べる。
// 声の一覧が空のときは、読み上げに失敗した言語だけに付ける。読み上げが使えない環境では何も付けない（全部に付いて誤解させないため）。
(function () {
    // 声の言語タグ → 言語選択の code の主な言語（古い呼び名・別名もそろえる）
    const ALIAS = { iw: 'he', in: 'id', tl: 'fil', no: 'nb', nn: 'nb', ji: 'yi' };
    const primary = (tag) => { const p = String(tag || '').replace('_', '-').toLowerCase().split('-')[0]; return ALIAS[p] || p; };
    const TRAD = ['zh-tw', 'zh-hk', 'zh-mo', 'zh-hant'];

    function haveVoice(code, tags, prims) {
        const c = String(code).toLowerCase();
        if (c === 'zh-tw') return TRAD.some(t => tags.has(t));        // 繁体字は、台湾・香港の声
        if (c === 'zh-hk') return tags.has('zh-hk') || tags.has('yue-hk') || tags.has('zh-mo') || prims.has('yue');   // 広東語は、香港の声
        if (c === 'zh-cn') return tags.has('zh-cn') || tags.has('zh-hans') || tags.has('zh-sg');
        return prims.has(primary(c));
    }

    // 読み上げに失敗した言語（media.js が端末に覚える）。声の一覧が取れない端末では、これだけが手がかり
    function remembered() {
        try { return new Set(JSON.parse(localStorage.getItem('tl_novoice_v1') || '[]')); } catch (e) { return new Set(); }
    }

    let found = false;       // 声の一覧が取れたか
    function mark() {
        if (!window.speechSynthesis || typeof speechSynthesis.getVoices !== 'function') return;
        const voices = speechSynthesis.getVoices() || [];
        found = voices.length > 0;
        const tags = new Set(voices.map(v => String(v.lang || '').replace('_', '-').toLowerCase()));
        const prims = new Set(voices.map(v => primary(v.lang)));
        const mem = remembered();
        let n = 0;
        document.querySelectorAll('.lang-opt[data-vcode]').forEach(el => {
            // 一覧が取れたらそれを信じる。空なら、読み上げに失敗した言語だけに付ける（全部に付けて誤解させない）
            const none = found ? !haveVoice(el.dataset.vcode, tags, prims) : mem.has(primary(el.dataset.vcode));
            const badge = el.querySelector('.nv');
            if (badge) badge.classList.toggle('hidden', !none);
            if (none) n++;
        });
        const note = document.getElementById('nv-note');
        if (note) note.classList.toggle('hidden', n === 0);
        const cnt = document.getElementById('nv-count');   // 確認用: この端末で取れた声の数
        if (cnt) cnt.textContent = (cnt.dataset.t || '').replace('{n}', voices.length);
    }

    mark();
    // iPhone は声の一覧が遅れて届き、届いた合図も来ないことがある。取れるまで、数秒のあいだ取り直す
    let tries = 0;
    const timer = setInterval(() => { mark(); if (found || ++tries >= 24) clearInterval(timer); }, 250);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) mark(); });
    window.addEventListener('pageshow', mark);
    if (window.speechSynthesis) {
        try { speechSynthesis.addEventListener('voiceschanged', mark); } catch (e) { try { speechSynthesis.onvoiceschanged = mark; } catch (e2) { /* 声の追加を待てないだけ */ } }
    }
    window.LangVoice = { mark, haveVoice };
})();
