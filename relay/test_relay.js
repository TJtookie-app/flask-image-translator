// 中継の動作確認: node relay/test_relay.js（偽の Google を立てて、中継を通す）
const http = require('http');
const assert = require('assert');
let seen = null;
const fake = http.createServer((req, res) => {
    let b = ''; req.on('data', d => b += d); req.on('end', () => {
        seen = { method: req.method, url: req.url, headers: req.headers, body: b };
        if (req.url.startsWith('/v1beta/fail')) { res.writeHead(400, { 'content-type': 'application/json' }); return res.end('{"error":{"code":400,"status":"FAILED_PRECONDITION","message":"User location is not supported for the API use."}}'); }
        res.writeHead(200, { 'content-type': 'application/json' }); res.end('{"ok":true,"echo":' + JSON.stringify(b) + '}');
    });
});
fake.listen(0, '127.0.0.1', async () => {
    process.env.RELAY_UPSTREAM = 'http://127.0.0.1:' + fake.address().port;
    process.env.RELAY_SECRET = 's3cret';
    const relay = require('./api/relay.js');
    const srv = http.createServer(relay);
    srv.listen(0, '127.0.0.1', async () => {
        const base = 'http://127.0.0.1:' + srv.address().port;
        const call = (path, opt = {}) => fetch(base + path, opt).then(async r => ({ status: r.status, text: await r.text(), region: r.headers.get('x-relay-region') }));
        const good = { 'x-relay-secret': 's3cret', 'x-goog-api-key': 'KEY123', 'content-type': 'application/json' };
        let r = await call('/v1beta/models/m:generateContent', { method: 'POST', headers: good, body: '{"a":1}' });
        assert.strictEqual(r.status, 200); assert.ok(r.text.includes('"ok":true'));
        assert.strictEqual(seen.url, '/v1beta/models/m:generateContent'); assert.strictEqual(seen.body, '{"a":1}');
        assert.strictEqual(seen.headers['x-goog-api-key'], 'KEY123'); assert.strictEqual(seen.headers['x-relay-secret'], undefined);
        r = await call('/api/relay/v1beta/models?pageSize=1', { headers: good });   // 先頭の /api/relay は取り除く
        assert.strictEqual(r.status, 200); assert.strictEqual(seen.url, '/v1beta/models?pageSize=1');
        r = await call('/v1beta/fail', { method: 'POST', headers: good, body: '{}' });   // Google の状態とエラー本文は、そのまま返す
        assert.strictEqual(r.status, 400); assert.ok(r.text.includes('location is not supported'));
        r = await call('/v1beta/models', { headers: { 'x-goog-api-key': 'KEY123' } }); assert.strictEqual(r.status, 401);
        r = await call('/v1beta/models', { headers: { ...good, 'x-relay-secret': 'wrong' } }); assert.strictEqual(r.status, 401);
        r = await call('/admin/x', { headers: good }); assert.strictEqual(r.status, 404);
        r = await call('/v1beta/models', { method: 'DELETE', headers: good }); assert.strictEqual(r.status, 405);
        process.env.RELAY_SECRET = ''; r = await call('/v1beta/models', { headers: good }); assert.strictEqual(r.status, 500);   // 合言葉が未設定なら、誰も通さない
        console.log('relay ok'); srv.close(); fake.close();
    });
});
