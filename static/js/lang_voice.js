// 言語選択の「読み上げなし」マーク（v1.17.31）: この端末（ブラウザ）の読み上げの声に無い言語に 🔇 を付ける。
// 端末ごとに違う（iPhone は最初から入っている声だけ）ので、固定の一覧ではなく、実行時に speechSynthesis.getVoices() で調べる。
// 声の一覧がまだ空のとき（読み込み中）・読み上げが使えない環境では、何も印を付けない（全部に付いて誤解させないため）。
(function () {
    // 声の言語タグ → 言語選択の code の主な言語（古い呼び名・別名もそろえる）
    const ALIAS = { iw: 'he', in: 'id', tl: 'fil', no: 'nb', nn: 'nb', ji: 'yi' };
    const primary = (tag) => { const p = String(tag || '').replace('_', '-').toLowerCase().split('-')[0]; return ALIAS[p] || p; };
    const TRAD = ['zh-tw', 'zh-hk', 'zh-mo', 'zh-hant'];

    function haveVoice(code, tags, prims) {
        const c = String(code).toLowerCase();
        if (c === 'zh-tw') return TRAD.some(t => tags.has(t));        // 繁体字は、台湾・香港の声
        if (c === 'zh-cn') return tags.has('zh-cn') || tags.has('zh-hans') || tags.has('zh-sg');
        return prims.has(primary(c));
    }

    function mark() {
        if (!window.speechSynthesis || typeof speechSynthesis.getVoices !== 'function') return;
        const voices = speechSynthesis.getVoices();
        if (!voices || !voices.length) return;
        const tags = new Set(voices.map(v => String(v.lang || '').replace('_', '-').toLowerCase()));
        const prims = new Set(voices.map(v => primary(v.lang)));
        let n = 0;
        document.querySelectorAll('.lang-opt[data-vcode]').forEach(el => {
            const none = !haveVoice(el.dataset.vcode, tags, prims);
            const badge = el.querySelector('.nv');
            if (badge) badge.classList.toggle('hidden', !none);
            if (none) n++;
        });
        const note = document.getElementById('nv-note');
        if (note) note.classList.toggle('hidden', n === 0);
    }

    mark();
    if (window.speechSynthesis) {
        try { speechSynthesis.addEventListener('voiceschanged', mark); } catch (e) { try { speechSynthesis.onvoiceschanged = mark; } catch (e2) { /* 声の追加を待てないだけ */ } }
    }
    window.LangVoice = { mark, haveVoice };
})();
