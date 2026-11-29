// 写真に訳を重ねる（v1.14.0 試作・オフライン画面だけ）: 読み取った行の位置（OfflineOCR.lastLines）に、行ごとの訳を、背景の色で塗って重ねる。すべて端末の中
const PhotoOverlay = (function () {
    const CJK = '\\u3000-\\u9fff\\uff00-\\uffef';
    const TOK = new RegExp('[' + CJK + ']|[^\\s' + CJK + ']+\\s*', 'g');
    const MAXLINES = 60;

    // 幅 maxW に収まるように、単語（日本語・中国語は1文字）ごとに折り返す
    function wrap(g, text, maxW) {
        const out = []; let cur = '';
        (text.match(TOK) || [text]).forEach((t) => {
            const next = cur + t;
            if (cur && g.measureText(next.trimEnd()).width > maxW) { out.push(cur.trimEnd()); cur = t.replace(/^\s+/, ''); } else cur = next;
        });
        if (cur.trim()) out.push(cur.trimEnd());
        return out;
    }

    // 枠 w×h に入る文字の大きさと行を選ぶ。1行のまま少し小さくして収まればそれ、だめなら2行 → 3行 → 4行（大きさは元の7割まで）
    function fit(g, text, w, h) {
        for (let n = 1; n <= 4; n++) {
            const f0 = Math.max(8, Math.floor((h / n) * 0.85));
            for (let f = f0; f >= Math.max(8, Math.floor(f0 * 0.7)); f -= 2) {
                g.font = f + 'px sans-serif';
                const ls = wrap(g, text, w);
                if (ls.length <= n) return { f, ls, lh: h / n };
            }
        }
        const f = Math.max(8, Math.floor((h / 4) * 0.85));
        g.font = f + 'px sans-serif';
        return { f, ls: wrap(g, text, w), lh: f * 1.15 };
    }

    // 枠のすぐ外側の色（紙や看板の地の色）。中央値なので、隣の行の文字が少し入っても、色が暗くならない
    function ring(src, b) {
        const P = 3, x = Math.max(0, Math.floor(b.x0 - P)), y = Math.max(0, Math.floor(b.y0 - P));
        const w = Math.max(1, Math.min(src.width - x, Math.ceil(b.x1 - b.x0 + P * 2))), h = Math.max(1, Math.min(src.height - y, Math.ceil(b.y1 - b.y0 + P * 2)));
        const d = src.getContext('2d').getImageData(x, y, w, h).data, ch = [[], [], []];
        for (let j = 0; j < h; j++) {
            for (let i = 0; i < w; i++) {
                const px = x + i, py = y + j;
                if (px >= b.x0 && px < b.x1 && py >= b.y0 && py < b.y1) continue;   // 文字のある中は使わない
                const k = (j * w + i) * 4; ch[0].push(d[k]); ch[1].push(d[k + 1]); ch[2].push(d[k + 2]);
            }
        }
        return ch.map((a) => (a.length ? a.sort((p, q) => p - q)[a.length >> 1] : 255));
    }

    // items: [{ box: { x0, y0, x1, y1 }, out: 訳 }]。src は変えずに、重ねた新しい canvas を返す
    function render(src, items) {
        const out = document.createElement('canvas'); out.width = src.width; out.height = src.height;
        const g = out.getContext('2d'); g.drawImage(src, 0, 0);
        items.forEach((it) => {
            const b = it.box, w = b.x1 - b.x0, h = b.y1 - b.y0;
            if (w < 4 || h < 4) return;
            const c = ring(src, b), lum = (c[0] * 299 + c[1] * 587 + c[2] * 114) / 1000, m = fit(g, it.out, w, h);
            g.fillStyle = 'rgb(' + c.join(',') + ')';
            g.fillRect(b.x0 - 2, b.y0 - 2, w + 4, Math.max(h, m.ls.length * m.lh) + 4);
            g.fillStyle = lum > 140 ? '#111' : '#fff'; g.textBaseline = 'middle'; g.font = m.f + 'px sans-serif';
            m.ls.forEach((l, i) => g.fillText(l, b.x0, b.y0 + m.lh * (i + 0.5), w));
        });
        return out;
    }

    // ---- 画面（オフライン画面に、読み取りのあとだけ出る） ----
    const $t = (id) => document.getElementById(id);
    let cur = null, busy = false;
    const say = (text, bad) => {
        const m = $t('omt-ov-msg');
        m.textContent = text || ''; m.classList.toggle('hidden', !text);
        m.classList.toggle('text-red-300', !!bad); m.classList.toggle('text-slate-300', !bad);
    };
    function reset() {
        const cv = $t('omt-ov');
        cv.classList.add('hidden'); $t('omt-ov-act').classList.add('hidden'); say('');
        $t('omt-ov-box').classList.toggle('hidden', !(cur && cur.lines.length));
    }

    async function go() {
        if (busy || !cur) return;
        busy = true; $t('omt-ov-btn').disabled = true;
        const to = $t('omt-tab-to').value, items = [], lines = cur.lines.slice(0, MAXLINES);
        try {
            for (let i = 0; i < lines.length; i++) {
                say(UI.pov_progress.replace('{n}', i + 1).replace('{m}', lines.length));
                const l = lines[i];
                if (!/\p{L}/u.test(l.text)) continue;                        // 数字や記号だけの行は、そのまま
                const r = await OfflineText.translate(l.text, to, cur.from);
                if (r.error) { say(r.error === 'failed' ? UI.pov_err : (UI['lo_msg_' + r.error] || UI.pov_err) + OfflineText.missingText(r.missing), true); return; }
                if (r.out && r.out !== l.text) items.push({ box: l, out: r.out });
            }
            const cv = $t('omt-ov'), res = render(cur.canvas, items);
            cv.width = res.width; cv.height = res.height; cv.getContext('2d').drawImage(res, 0, 0);
            cv.classList.remove('hidden'); $t('omt-ov-act').classList.remove('hidden'); say(UI.pov_note);
        } catch (e) { say(UI.pov_err + ' (' + ((e && e.message) || e) + ')', true); }
        finally { busy = false; $t('omt-ov-btn').disabled = false; }
    }

    // 保存・共有: 共有できる端末（iPhone）は共有シート（「画像を保存」）、できなければダウンロード
    function save() {
        $t('omt-ov').toBlob(async (blob) => {
            if (!blob) return;
            const file = new File([blob], 'tookie-translated.png', { type: 'image/png' });
            try {
                if (navigator.canShare && navigator.canShare({ files: [file] })) { await navigator.share({ files: [file] }); return; }
            } catch (e) { if (e && e.name === 'AbortError') return; }
            const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = file.name;
            document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        }, 'image/png');
    }

    if ($t('omt-ov-box') && typeof OfflineText !== 'undefined') {
        document.addEventListener('omt-photo-read', (e) => { cur = e.detail && e.detail.lines && e.detail.lines.length ? e.detail : null; reset(); });
        $t('omt-ov-btn').addEventListener('click', go);
        $t('omt-ov-save').addEventListener('click', save);
        $t('omt-ov-close').addEventListener('click', () => { cur = null; reset(); });
    }
    return { render, fit, wrap, ring };
})();
