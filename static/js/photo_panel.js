// 写真の範囲選びの画面（v1.13.0 オフラインの「写真から読み取る」、v1.15.0 でオンラインの画像・カメラにも）: 範囲を指で選ぶ・90度回す・傾きを直す・暗さ/影の補正・白い文字・縦書き・並び方
const PhotoPanel = (function () {
    const $ = (id) => document.getElementById(id);
    const GRAB = 28, MIN = 16;          // 角をつかめる広さ・範囲の最小（画面の画素）
    let src = null, work = null, scale = 1, rect = null, drag = null, done = null;
    const st = { turns: 0, tilt: 0 };
    const cv = () => $('omt-pv');

    // 回した絵（work）を作り直して、画面に合わせる。範囲は全体に戻す
    function rebuild() {
        work = OcrImage.rotate(src, st.turns, st.tilt);
        const maxW = Math.min(cv().parentElement.clientWidth || 340, 560), maxH = Math.max(200, window.innerHeight * 0.55);
        scale = Math.min(maxW / work.width, maxH / work.height);
        cv().width = Math.round(work.width * scale); cv().height = Math.round(work.height * scale);
        rect = { x: 0, y: 0, w: work.width, h: work.height };
        draw();
    }
    const full = () => rect.w >= work.width - 1 && rect.h >= work.height - 1;
    const prev = () => ({ x: rect.x * scale, y: rect.y * scale, w: rect.w * scale, h: rect.h * scale });

    function draw() {
        const c = cv(), g = c.getContext('2d'), r = prev();
        g.drawImage(work, 0, 0, c.width, c.height);
        g.fillStyle = 'rgba(0,0,0,.55)';
        g.fillRect(0, 0, c.width, r.y); g.fillRect(0, r.y + r.h, c.width, c.height - r.y - r.h);
        g.fillRect(0, r.y, r.x, r.h); g.fillRect(r.x + r.w, r.y, c.width - r.x - r.w, r.h);
        g.strokeStyle = '#818cf8'; g.lineWidth = 2; g.strokeRect(r.x, r.y, r.w, r.h);
        g.fillStyle = '#818cf8';
        [[r.x, r.y], [r.x + r.w, r.y], [r.x, r.y + r.h], [r.x + r.w, r.y + r.h]].forEach((p) => g.fillRect(p[0] - 7, p[1] - 7, 14, 14));
    }

    const pos = (e) => {
        const b = cv().getBoundingClientRect();
        return { x: Math.max(0, Math.min(cv().width, (e.clientX - b.left) * (cv().width / b.width))), y: Math.max(0, Math.min(cv().height, (e.clientY - b.top) * (cv().height / b.height))) };
    };
    const setRect = (x0, y0, x1, y1) => {            // 画面の画素の2点 → 範囲（絵の画素）
        rect = { x: Math.min(x0, x1) / scale, y: Math.min(y0, y1) / scale, w: Math.abs(x1 - x0) / scale, h: Math.abs(y1 - y0) / scale };
    };

    function down(e) {
        const p = pos(e), r = prev();
        const cs = [[r.x, r.y], [r.x + r.w, r.y], [r.x, r.y + r.h], [r.x + r.w, r.y + r.h]];
        let k = -1;
        cs.forEach((c, i) => { if (Math.abs(p.x - c[0]) < GRAB && Math.abs(p.y - c[1]) < GRAB && (k < 0 || Math.hypot(p.x - c[0], p.y - c[1]) < Math.hypot(p.x - cs[k][0], p.y - cs[k][1]))) k = i; });
        if (k >= 0) drag = { mode: 'corner', fx: cs[3 - k][0], fy: cs[3 - k][1] };      // 向かい合う角を動かさない
        else if (!full() && p.x > r.x && p.x < r.x + r.w && p.y > r.y && p.y < r.y + r.h) drag = { mode: 'move', dx: p.x - r.x, dy: p.y - r.y };   // 全体のままのときは、動かす所が無いので、新しく選ぶ
        else drag = { mode: 'new', x0: p.x, y0: p.y };
        cv().setPointerCapture(e.pointerId); e.preventDefault();
    }
    function move(e) {
        if (!drag) return;
        const p = pos(e), c = cv();
        if (drag.mode === 'corner') setRect(drag.fx, drag.fy, p.x, p.y);
        else if (drag.mode === 'new') setRect(drag.x0, drag.y0, p.x, p.y);
        else {
            const r = prev();
            rect.x = Math.max(0, Math.min(c.width - r.w, p.x - drag.dx)) / scale; rect.y = Math.max(0, Math.min(c.height - r.h, p.y - drag.dy)) / scale;
        }
        draw();
    }
    function up() {
        if (!drag) return;
        drag = null;
        const r = prev();
        if (r.w < MIN || r.h < MIN) { rect = { x: 0, y: 0, w: work.width, h: work.height }; draw(); }       // 小さすぎる範囲は、全体に戻す
    }

    function close(result) {
        $('omt-panel').classList.add('hidden'); src = work = null;
        const d = done; done = null; if (d) d(result);
    }

    // 写真（File か canvas）を開いて、選んだ結果 { canvas, fix, invert, psm, vertical } か、やめたとき null を返す。
    // opt.online: オンライン用（縦書き・並び方は出さない。補正は初め OFF）。opt.host: 画面を出す場所の要素（無ければ、いまの場所）
    async function open(source, japanese, opt) {
        opt = opt || {};
        if (done) close(null);
        src = typeof HTMLCanvasElement !== 'undefined' && source instanceof HTMLCanvasElement ? source : await OcrImage.fromFile(source, 1800);
        st.turns = 0; st.tilt = 0;
        const panel = $('omt-panel');
        if (opt.host && panel.parentElement !== opt.host) opt.host.insertBefore(panel, opt.host.firstChild);
        $('omt-pv-title').textContent = UI[opt.online ? 'ocr_p_title_on' : 'ocr_p_title'] || UI.ocr_p_title;
        $('omt-pv-go').textContent = UI[opt.online ? 'ocr_p_go_on' : 'ocr_p_go'] || UI.ocr_p_go;
        $('omt-pv-psm').classList.toggle('hidden', !!opt.online);
        $('omt-pv-tilt').value = 0; $('omt-pv-deg').textContent = '0°'; $('omt-pv-fix').checked = !opt.online; $('omt-pv-inv').checked = false;
        $('omt-pv-vert').checked = false; $('omt-pv-psm').value = '3'; $('omt-pv-vertrow').classList.toggle('hidden', !japanese || !!opt.online);
        panel.classList.remove('hidden');
        rebuild();
        panel.scrollIntoView({ block: 'nearest' });
        return new Promise((ok) => { done = ok; });
    }

    const c = cv();
    if (c) {
        c.addEventListener('pointerdown', down); c.addEventListener('pointermove', move);
        c.addEventListener('pointerup', up); c.addEventListener('pointercancel', up);
        $('omt-pv-l').addEventListener('click', () => { st.turns = (st.turns + 3) % 4; rebuild(); });
        $('omt-pv-r').addEventListener('click', () => { st.turns = (st.turns + 1) % 4; rebuild(); });
        $('omt-pv-all').addEventListener('click', () => { rect = { x: 0, y: 0, w: work.width, h: work.height }; draw(); });
        $('omt-pv-tilt').addEventListener('input', (e) => { st.tilt = parseFloat(e.target.value) || 0; $('omt-pv-deg').textContent = st.tilt + '°'; rebuild(); });
        $('omt-pv-cancel').addEventListener('click', () => close(null));
        $('omt-pv-go').addEventListener('click', () => {
            const vertical = $('omt-pv-vert').checked && !$('omt-pv-vertrow').classList.contains('hidden');
            const out = { canvas: OcrImage.crop(work, rect), fix: $('omt-pv-fix').checked, invert: $('omt-pv-inv').checked, vertical, psm: vertical ? '5' : $('omt-pv-psm').value };
            close(out);
        });
    }
    return { open };
})();
