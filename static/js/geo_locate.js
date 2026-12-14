// 「Near me」ボタン（v1.17.37）: Globe のとき、押された場合だけ、端末の位置情報を1回だけ聞き、
// 地図をその場所へ動かして、その場所の言語を候補に出す。現在地は、端末の中だけで使う（送らない・保存しない）。
// 位置情報の API を使うのは、このファイルの、ボタンを押したときの処理だけ（ページを開いたときは、何も聞かない）。
(function () {
    const btn = document.getElementById('geo-near'), note = document.getElementById('geo-note');
    if (!btn || !note || !window.GeoExplore) return;
    const label = btn.querySelector('.geo-near-t');
    let busy = false, timer = 0;
    function say(msg) {
        note.textContent = msg; note.hidden = !msg;
        clearTimeout(timer);
        if (msg) timer = setTimeout(() => say(''), 7000);
    }
    function done() { busy = false; btn.disabled = false; btn.classList.remove('busy'); label.textContent = 'Near me'; }
    const WHY = {
        1: 'Location was not allowed. You can still tap the map.',
        2: 'Could not find your location. Tap the map instead.',
        3: 'It took too long. Try again, or tap the map.',
    };
    btn.addEventListener('click', () => {
        if (busy) return;
        if (!navigator.geolocation) { say('Location is not available here. Tap the map instead.'); return; }
        busy = true; btn.disabled = true; btn.classList.add('busy'); label.textContent = 'Locating…'; say('');
        navigator.geolocation.getCurrentPosition((pos) => {
            done();
            window.GeoExplore.goTo(pos.coords.latitude, pos.coords.longitude);
            say('Showing languages near you. Your location stays on this device.');
        }, (err) => {
            done();
            say(WHY[err && err.code] || WHY[2]);
        }, { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 });
    });
})();
