// 画像の重ね翻訳（1/6）: 画像の縮小・重ね表示。続きは overlay_style.js（色・書体・傾きを元に合わせる）/ overlay_pick.js（タップで選ぶ）/ overlay_zoom.js / overlay_save.js / overlay_boot.js
// 画像の重ね翻訳（画像・カメラの結果に、訳文を文字の位置へ重ねて表示）
// 操作: 重ね表示の切り替え / 一覧で見る / 拡大 / 画像として保存。PDF 翻訳は pdf.js
const IMG_MAX_SIDE = 1600;
// 画面の部品（templates/components/overlay_box.html）ごとの設定。key = 直前の画像を置く sessionStorage（タブを閉じると消える）
const OV_VIEWS = {
    image: { p: 'overlay', key: 'tl_last_img' },
    camera: { p: 'ovc', key: 'tl_last_img_camera' },
};
const ovState = {};   // mode -> { blocks, imgUrl, sel（選んだブロックの番号の集合）, on（選んだ部分を訳文で置き換える）, list（画像が無いときの一覧）, observed }

const isPdf = (f) => f && (f.type === 'application/pdf' || /\.pdf$/i.test(f.name || ''));

// ---- 画像を縮小（アップロードを軽くし、表示用に端末へ保持する） ----
function loadBitmap(file) {
    if (window.createImageBitmap) return createImageBitmap(file);
    return new Promise((resolve, reject) => {
        const url = URL.createObjectURL(file), img = new Image();
        img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
        img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('decode')); };
        img.src = url;
    });
}

async function downscaleImage(file) {
    try {
        const bmp = await loadBitmap(file);
        const w0 = bmp.width, h0 = bmp.height;
        if (!w0 || !h0) return null;
        const k = Math.min(1, IMG_MAX_SIDE / Math.max(w0, h0));
        const c = document.createElement('canvas');
        c.width = Math.round(w0 * k);
        c.height = Math.round(h0 * k);
        c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
        return await new Promise(res => c.toBlob(b => res(b), 'image/jpeg', 0.85));
    } catch (e) { return null; }
}

function blobToDataURL(blob) {
    return new Promise((resolve, reject) => {
        const r = new FileReader();
        r.onload = () => resolve(String(r.result));
        r.onerror = () => reject(r.error);
        r.readAsDataURL(blob);
    });
}

function storeLastImage(url, mode) {
    const key = (OV_VIEWS[mode || 'image'] || OV_VIEWS.image).key;
    try { if (url) sessionStorage.setItem(key, url); else sessionStorage.removeItem(key); } catch (e) {
        try { sessionStorage.removeItem(key); } catch (e2) {}
    }
}
function lastImage(mode) {
    try { return sessionStorage.getItem((OV_VIEWS[mode || 'image'] || OV_VIEWS.image).key) || ''; } catch (e) { return ''; }
}

// ---- 重ね表示 ----
function fitBlock(el) {
    const layer = el.parentElement, b = el._b, styled = !!(b && b.style);
    if (styled && layer && layer.clientWidth) ovPlace(el, b, layer.clientWidth, layer.clientHeight);   // 傾き・大きさは px で決める
    const h = el.clientHeight, w = el.clientWidth;
    if (!h || !w) return;
    let fs = styled ? ovStartSize(el, h) : Math.min(h * 0.85, 40);
    el.style.fontSize = fs + 'px';
    while (fs > 7 && (el.scrollHeight > h + 1 || el.scrollWidth > w + 1)) { fs -= 1; el.style.fontSize = fs + 'px'; }
}
// 結果の写真の枠: 横幅いっぱいまで広げ、高さが画面の半分を超えるときは高さで止める（枠は写真にぴったりなので、重ねた訳文の位置は合う）
function ovSizeStage(mode) {
    const el = ovEls(mode), img = el.img, avail = el.box ? el.box.clientWidth : 0;
    if (!img || !img.naturalWidth || !img.naturalHeight || !avail) return;
    const w = Math.min(avail, window.innerHeight * 0.5 * img.naturalWidth / img.naturalHeight + 2);   // +2 は枠線の分
    el.stage.style.width = Math.round(w) + 'px';
}
function fitLayer(layer) { if (layer) layer.querySelectorAll('.ov-block').forEach(fitBlock); }

// 訳文のブロックを置く（結果の枠と拡大表示で共通）。タップで原文 ⇄ 訳文
function fillLayer(layer, blocks) {
    layer.replaceChildren();
    blocks.forEach(b => {
        const [y0, x0, y1, x1] = b.box;
        const el = document.createElement('div');
        el.className = 'ov-block';
        el.dir = 'auto';
        el.style.cssText = `left:${x0 / 10}%;top:${y0 / 10}%;width:${(x1 - x0) / 10}%;height:${(y1 - y0) / 10}%;`;
        el.textContent = b.translation;
        el.title = b.text || '';
        ovStyleBlock(el, b);
        let showing = 'tr';
        el.addEventListener('click', () => {
            if (!b.text) return;
            showing = showing === 'tr' ? 'src' : 'tr';
            el.textContent = showing === 'tr' ? b.translation : b.text;
            el.classList.toggle('ov-src', showing === 'src');
            fitBlock(el);
        });
        layer.appendChild(el);
    });
}

function ovEls(mode) {
    const p = OV_VIEWS[mode].p;
    return { box: $(p + '-box'), stage: $(p + '-stage'), img: $(p + '-img'), layer: $(p + '-layer'), list: $(p + '-list'),
        toggle: $(p + '-toggle'), selbtn: $(p + '-selbtn'), copy: $(p + '-copy'), zoom: $(p + '-zoom'), save: $(p + '-save') };
}

// 状態（選んだ部分・置き換え）に合わせて、表示とボタンを整える
function ovApply(mode) {
    const st = ovState[mode], el = ovEls(mode);
    if (!st || !el.box) return;
    const hasImg = !!st.imgUrl;
    st.list = !hasImg;                             // 画像を保持できなかったときだけ、一覧だけを見せる
    el.stage.classList.toggle('hidden', !hasImg);
    el.list.classList.remove('hidden');
    el.toggle.classList.toggle('hidden', !hasImg);
    el.toggle.textContent = st.on && st.sel.size ? UI.ov_hide : UI.ov_instant;
    el.selbtn.classList.toggle('hidden', !hasImg);
    el.selbtn.textContent = st.sel.size === st.blocks.length ? UI.ov_select_none : UI.ov_select_all;
    el.zoom.classList.toggle('hidden', !hasImg);
    el.save.classList.toggle('hidden', !hasImg);
    pickRender(mode);
}

function renderOverlay(blocks, imgUrl, mode) {
    mode = mode || 'image';
    const el = ovEls(mode);
    if (!el.box) return;
    const st = ovState[mode] = Object.assign(ovState[mode] || {}, { blocks, imgUrl: imgUrl || '', sel: new Set(), on: false, list: false });
    el.box.classList.remove('hidden');
    if (st.imgUrl) {
        el.img.src = st.imgUrl;
        if (!el.stage._ovWatch) {   // タブが開いたとき・回転したとき・写真が読み込めたときに、大きさを合わせ直す（要素ごとに1回だけ）
            el.stage._ovWatch = true;
            const refit = () => { ovSizeStage(mode); fitLayer(el.layer); };
            if (window.ResizeObserver) { const ro = new ResizeObserver(refit); ro.observe(el.box); ro.observe(el.stage); }
            else window.addEventListener('resize', refit);
            el.img.addEventListener('load', refit);
        }
        if (el.img.complete) ovSizeStage(mode);
    }
    ovApply(mode);
    if (st.imgUrl) {   // 写真の色を測れたら、元の文字の色・背景に合わせて描き直す
        const blocks0 = st.blocks;
        ovAddStyles(st).then(ok => { if (ok && ovState[mode] === st && st.blocks === blocks0) ovApply(mode); });
    }
}

// ---- 片づける: 写真・重ね表示・一覧と、その結果カードを消す（履歴は消えない）。新しい写真を選んだときも同じ ----
function ovClear(mode) {
    const el = ovEls(mode);
    delete ovState[mode];
    storeLastImage('', mode);
    if (el.box) el.box.classList.add('hidden');
    if (el.layer) el.layer.replaceChildren();
    if (el.list) el.list.replaceChildren();
    if (el.img) el.img.removeAttribute('src');
    const card = $('resultText-' + mode), rc = card && card.closest('.rc-box');
    if (rc) rc.remove();
}

// ×ボタン: 片づけて、次の写真を選べる状態に戻す
function ovClose(mode) {
    ovClear(mode);
    if (mode === 'image') {
        const f = document.querySelector('#tab-image input[type=file]');
        if (f) f.value = '';
        if ($('img-file-name')) $('img-file-name').textContent = '';
    } else {
        $('camera_data').value = '';
        $('camera-preview').removeAttribute('src');
        $('camera-preview').classList.add('hidden');
        $('camera-placeholder').classList.remove('hidden');
        $('camera-submit-btn').disabled = true;
        const l = $('camera-open-btn').querySelector('.btn-label');
        if (l && UI.btn_camera_start) l.textContent = UI.btn_camera_start;
    }
}

function ovAction(p, action) {
    const mode = Object.keys(OV_VIEWS).find(m => OV_VIEWS[m].p === p);
    if (mode && action === 'close') return ovClose(mode);
    const st = mode && ovState[mode];
    if (!st) return;
    if (action === 'toggle') ovToggleOn(mode);
    else if (action === 'select') ovSelectAll(mode);
    else if (action === 'copy') ovCopyPicked(mode);
    else if (action === 'zoom') openZoom(mode);
    else if (action === 'save') saveOverlayImage(mode);
}
