// オンラインの画像タブ・カメラで、送る前に範囲・向き・傾きを選ぶ（v1.15.0）。画面は offline と同じ（photo_panel.js）。選んだ範囲を、そのまま翻訳に送る（重ね表示も、この絵の上に出る）
const PhotoOnline = (function () {
    const $o = (id) => document.getElementById(id);
    const jpeg = (canvas, q) => canvas.toDataURL('image/jpeg', q);
    const usable = () => typeof PhotoPanel !== 'undefined' && typeof OcrImage !== 'undefined' && !!$o('omt-panel');

    // 選んだ結果の canvas。補正（暗さ・影・白い文字）を選んだときだけ、下ごしらえをする
    function finish(sel) {
        return sel.fix || sel.invert ? OcrImage.prepare(sel.canvas, { fix: sel.fix, invert: sel.invert }) : sel.canvas;
    }

    // 画像タブ: ファイルを選んだとき。PDF と、ブラウザが読めない形式（HEIC など）は、そのまま。やめたときは、選び直しにする
    async function chosen(input) {
        const name = $o('img-file-name'), file = input.files && input.files[0];
        name.textContent = file ? file.name : '';
        if (file && typeof ovClear === 'function') ovClear('image');   // 前の写真・結果を残さない
        if (!file || !usable() || (typeof isPdf === 'function' && isPdf(file))) return;
        input.value = '';                                         // 選ぶ画面を出している間は、送れない
        let sel = null;
        try { sel = await PhotoPanel.open(file, false, { online: true, host: $o('tab-image') }); }
        catch (e) { restore(input, file, name); return; }          // 読めない形式は、そのまま使う
        if (!sel) { name.textContent = ''; return; }
        const blob = await new Promise((ok) => finish(sel).toBlob(ok, 'image/jpeg', 0.9));
        if (!blob) { restore(input, file, name); return; }
        const dt = new DataTransfer();
        dt.items.add(new File([blob], 'image.jpg', { type: 'image/jpeg' }));
        input.files = dt.files;
        name.textContent = file.name + ' ' + (UI.pv_adjusted || '');
    }
    function restore(input, file, name) {
        try { const dt = new DataTransfer(); dt.items.add(file); input.files = dt.files; name.textContent = file.name; } catch (e) { /* そのまま */ }
    }

    // カメラ: 撮った（選んだ）写真の data URL。選んだ範囲の data URL を返す。やめたとき null、使えないとき・読めないときは、そのまま
    async function adjustDataUrl(dataUrl) {
        if (!usable()) return dataUrl;
        let src;
        try {
            src = await new Promise((ok, ng) => {
                const im = new Image(); im.onload = () => { const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight; c.getContext('2d').drawImage(im, 0, 0); ok(c); }; im.onerror = ng; im.src = dataUrl;
            });
        } catch (e) { return dataUrl; }
        const sel = await PhotoPanel.open(src, false, { online: true, host: $o('tab-camera') });
        return sel ? jpeg(finish(sel), 0.85) : null;
    }
    return { chosen, adjustDataUrl };
})();
function imageChosen(input) { return PhotoOnline.chosen(input); }
