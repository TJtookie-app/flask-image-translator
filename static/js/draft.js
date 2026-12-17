// 入力の下書き（v1.17.48）: アプリを開き直したとき、テキスト欄に打っていた文章を、元に戻す。設定「入力を残す」（既定: 残す）がオフなら、保存も復元もしない。
// この端末の localStorage（tl_draft_v1）にだけ置く。サーバーには送らない。欄を空にしたら、その分は消える。「全データ削除」でも消える（tl_ で始まるキー）。
(function () {
    const KEY = 'tl_draft_v1', MAX = 5000;
    const FIELDS = [['text', 'textarea[name=direct_text]'], ['voice', '#voice_text']];   // [保存名, 欄]
    const keepOn = () => { try { return loadSettings().keep !== false; } catch (e) { return true; } };
    const read = () => { try { const v = JSON.parse(localStorage.getItem(KEY) || '{}'); return v && typeof v === 'object' ? v : {}; } catch (e) { return {}; } };
    const write = (o) => { try { if (Object.keys(o).length) localStorage.setItem(KEY, JSON.stringify(o)); else localStorage.removeItem(KEY); } catch (e) {} };
    const els = () => FIELDS.map(([k, sel]) => [k, document.querySelector(sel)]).filter((p) => p[1]);
    let timer = 0;

    function save() {
        timer = 0;
        if (!keepOn()) { write({}); return; }
        const o = read();
        els().forEach(([k, el]) => { const v = el.value; if (v.trim()) o[k] = v.slice(0, MAX); else delete o[k]; });
        write(o);
    }
    function schedule() { if (timer) clearTimeout(timer); timer = setTimeout(save, 300); }
    function restore() {
        if (!keepOn()) { write({}); return; }
        const o = read();
        els().forEach(([k, el]) => {
            if (el.value.trim() || typeof o[k] !== 'string' || !o[k]) return;   // 翻訳した直後など、すでに文章があるときは、そのまま
            el.value = o[k].slice(0, el.maxLength > 0 ? el.maxLength : MAX);
            el.dispatchEvent(new Event('input', { bubbles: true }));            // 文字数などの表示も合わせる
        });
    }
    function bind() {
        els().forEach(([, el]) => el.addEventListener('input', schedule));
        window.addEventListener('pagehide', () => { if (timer) { clearTimeout(timer); save(); } });
        document.addEventListener('tl:keep', () => { if (!keepOn()) write({}); else save(); });   // 設定を変えた直後
        restore();
    }
    window.Draft = { save, restore, clear: () => write({}) };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind); else bind();
})();
