// TOOKIE 用の Gemini 中継（v1.17.10）。Render → この中継（米国リージョン）→ Google の順につなぐ。
// Google が Render の通信元を「User location is not supported」と断るときの回避用。
// ・合言葉（環境変数 RELAY_SECRET と、ヘッダ x-relay-secret が同じ）のときだけ通す
// ・API キーはここには置かない。Render が x-goog-api-key で送ってきたものを、そのまま Google へ渡す（ログにも出さない）
// ・通すのは /v1, /v1beta, /v1alpha の下だけ
const crypto = require('crypto');

const UPSTREAM = (process.env.RELAY_UPSTREAM || 'https://generativelanguage.googleapis.com').replace(/\/+$/, '');
const ALLOWED_PATH = /^\/(v1|v1beta|v1alpha)\//;
const FORWARD = ['content-type', 'accept', 'x-goog-api-key'];
const TIMEOUT_MS = 55000;

function sameSecret(a, b) {
    const x = Buffer.from(String(a || '')), y = Buffer.from(String(b || ''));
    return x.length === y.length && x.length > 0 && crypto.timingSafeEqual(x, y);
}

async function readBody(req) {
    if (req.body !== undefined && req.body !== null) {      // Vercel が先に読み取っていたとき
        if (Buffer.isBuffer(req.body) || typeof req.body === 'string') return req.body;
        return JSON.stringify(req.body);
    }
    const chunks = [];
    for await (const c of req) chunks.push(c);
    return Buffer.concat(chunks);
}

function send(res, status, obj) {
    res.statusCode = status;
    res.setHeader('content-type', 'application/json; charset=utf-8');
    res.setHeader('cache-control', 'no-store');
    res.end(JSON.stringify(obj));
}

module.exports = async (req, res) => {
    const secret = process.env.RELAY_SECRET || '';
    if (!secret) return send(res, 500, { error: { code: 500, status: 'RELAY_NOT_CONFIGURED', message: 'RELAY_SECRET is not set' } });
    if (!sameSecret(req.headers['x-relay-secret'], secret)) return send(res, 401, { error: { code: 401, status: 'RELAY_UNAUTHORIZED', message: 'bad relay secret' } });

    const path = String(req.url || '/').replace(/^\/api\/relay(?=\/|\?|$)/, '') || '/';
    if (!ALLOWED_PATH.test(path)) return send(res, 404, { error: { code: 404, status: 'RELAY_PATH', message: 'path not allowed' } });
    if (!['GET', 'POST'].includes(req.method)) return send(res, 405, { error: { code: 405, status: 'RELAY_METHOD', message: 'method not allowed' } });

    const headers = {};
    for (const h of FORWARD) if (req.headers[h]) headers[h] = req.headers[h];
    const init = { method: req.method, headers, signal: AbortSignal.timeout(TIMEOUT_MS) };
    if (req.method === 'POST') init.body = await readBody(req);

    let up;
    try {
        up = await fetch(UPSTREAM + path, init);
    } catch (e) {
        const timeout = e && (e.name === 'TimeoutError' || e.name === 'AbortError');
        return send(res, timeout ? 504 : 502, { error: { code: timeout ? 504 : 502, status: timeout ? 'RELAY_TIMEOUT' : 'RELAY_UPSTREAM', message: 'could not reach Google' } });
    }
    const buf = Buffer.from(await up.arrayBuffer());
    res.statusCode = up.status;
    res.setHeader('content-type', up.headers.get('content-type') || 'application/json');
    res.setHeader('cache-control', 'no-store');
    res.setHeader('x-relay-region', process.env.VERCEL_REGION || 'local');
    res.end(buf);
};

module.exports.config = { api: { bodyParser: false } };
