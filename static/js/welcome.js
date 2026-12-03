// はじめの案内（v1.17.3）: 初めて開いたとき1回だけ出す。設定の「はじめの案内を見る」から、いつでも出せる
//  ① ホーム画面に追加（すでにホーム画面のアプリなら出さない） ② オフラインの準備 ③ つながりの表示 ④ 使い方のコツ
const Welcome = (function () {
    const KEY = 'tl_welcome_v1';
    let el = null, prevFocus = null;

    const standalone = () => (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) || window.navigator.standalone === true;
    const isIos = () => { const ua = navigator.userAgent || ''; return /iphone|ipad|ipod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1); };
    const seen = () => { try { return localStorage.getItem(KEY) === '1'; } catch (e) { return true; } };   // 保存できない環境では出さない（毎回出てしまうため）
    const mark = () => { try { localStorage.setItem(KEY, '1'); } catch (e) {} };

    function step(icon, title, body, action) {
        const d = document.createElement('div');
        d.className = 'wl-step';
        const i = document.createElement('span'); i.className = 'wl-ic'; i.innerHTML = '<i class="fa-solid ' + icon + '"></i>';
        const t = document.createElement('div'); t.className = 'wl-tx';
        const h = document.createElement('p'); h.className = 'wl-h'; h.textContent = title;
        const p = document.createElement('p'); p.className = 'wl-p'; p.textContent = body;
        t.append(h, p);
        if (action) t.appendChild(action);
        d.append(i, t);
        return d;
    }

    function close() {
        mark();
        if (el) { el.remove(); el = null; }
        document.removeEventListener('keydown', onKey);
        if (prevFocus && prevFocus.focus) { try { prevFocus.focus(); } catch (e) {} }
    }
    function onKey(ev) { if (ev.key === 'Escape') close(); }

    function open() {
        if (el) return;
        prevFocus = document.activeElement;
        el = document.createElement('div');
        el.className = 'wl-overlay';
        el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-labelledby', 'wl-title');
        const box = document.createElement('div'); box.className = 'wl-box';
        const title = document.createElement('h2'); title.id = 'wl-title'; title.className = 'wl-title'; title.textContent = UI.wl_title;
        box.appendChild(title);

        if (!standalone()) box.appendChild(step('fa-mobile-screen', UI.wl_install_t, (isIos() ? UI.install_ios : UI.wl_install_other) + ' ' + UI.wl_install_note));
        const go = document.createElement('button');
        go.type = 'button'; go.className = 'wl-link'; go.textContent = UI.wl_offline_btn;
        go.addEventListener('click', () => { close(); if (typeof switchTab === 'function') switchTab('history'); if (typeof setHistFilter === 'function') setHistFilter('offline'); });
        box.appendChild(step('fa-download', UI.wl_offline_t, UI.wl_offline_p, go));
        box.appendChild(step('fa-wifi', UI.wl_net_t, UI.wl_net_p));
        box.appendChild(step('fa-lightbulb', UI.wl_tips_t, UI.wl_tips_p));

        const ok = document.createElement('button');
        ok.type = 'button'; ok.className = 'wl-ok'; ok.textContent = UI.wl_ok;
        ok.addEventListener('click', close);
        box.appendChild(ok);
        el.appendChild(box);
        document.body.appendChild(el);
        document.addEventListener('keydown', onKey);
        ok.focus();
    }

    const btn = document.getElementById('welcome-open');
    if (btn) btn.addEventListener('click', open);
    // 自動テスト用のブラウザ（navigator.webdriver）では、自動では出さない（画面テストの邪魔になるため）。設定のボタンからは出せる
    if (!seen() && !window.IS_OFFLINE_PAGE && !navigator.webdriver) setTimeout(() => { if (!seen()) open(); }, 900);

    return { open, close, get isOpen() { return !!el; } };
})();
