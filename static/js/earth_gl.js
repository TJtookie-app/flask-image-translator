// Earth（v1.17.42）の球を描く部分（WebGL）。地球の画像（static/earth/earth.webp。等距円筒図法・横4096×縦2048）を、球に貼って描く。
// 描くのは、動いている間と、大きさが変わったときだけ（geo_earth.js が呼ぶ）。WebGL が使えない・画像が大きすぎるときは、create が null を返す。
const EarthGL = (() => {
    const VS = 'attribute vec2 p; void main() { gl_Position = vec4(p, 0.0, 1.0); }';
    const FS = [
        'precision highp float;',
        'uniform vec2 res; uniform vec2 c; uniform float R, lon0, lat0, gain; uniform sampler2D tex;',
        'const float PI = 3.14159265;',
        'float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }',
        'void main() {',
        '  vec2 px = vec2(gl_FragCoord.x, res.y - gl_FragCoord.y);',
        '  vec2 q = (px - c) / R; q.y = -q.y;',
        '  float r2 = dot(q, q), rr = sqrt(r2);',
        '  vec3 col = vec3(0.024, 0.031, 0.078);',
        '  vec2 g = floor(px / 3.0); float h = hash(g);',
        '  if (h > 0.9965) col += vec3(0.35 + 0.5 * hash(g + 1.0));',                               // 星
        '  float d = (rr - 1.0) * 16.0, halo = exp(-d * d) * 0.7;',                                  // 大気のにじみ
        '  col += halo * vec3(0.27, 0.55, 0.9);',
        '  if (rr < 1.0) {',
        '    float z = sqrt(1.0 - r2), s0 = sin(lat0), c0 = cos(lat0);',
        '    float lat = asin(clamp(z * s0 + q.y * c0, -1.0, 1.0));',
        '    float lon = lon0 + atan(q.x, z * c0 - q.y * s0);',
        '    vec3 t = texture2D(tex, vec2((lon + PI) / (2.0 * PI), (PI * 0.5 - lat) / PI)).rgb * gain;',
        '    t *= 0.52 + 0.48 * pow(z, 0.45);',                                                     // 縁を少し暗く（丸み）
        '    float edge = 1.0 - smoothstep(1.0 - 1.5 / R, 1.0, rr);',
        '    col = mix(col, t, edge);',
        '  }',
        '  gl_FragColor = vec4(col, 1.0);',
        '}',
    ].join('\n');

    function shader(gl, type, src) {
        const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error('shader');
        return s;
    }
    function create(canvas, image) {
        let gl = null;
        try { gl = canvas.getContext('webgl', { antialias: false, alpha: false, powerPreference: 'low-power' }) || canvas.getContext('experimental-webgl'); } catch (e) { return null; }
        if (!gl || image.width > gl.getParameter(gl.MAX_TEXTURE_SIZE)) return null;
        try {
            const pr = gl.createProgram();
            gl.attachShader(pr, shader(gl, gl.VERTEX_SHADER, VS)); gl.attachShader(pr, shader(gl, gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr);
            if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return null;
            gl.useProgram(pr);
            const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
            gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);   // 画面全体を覆う三角形
            const loc = gl.getAttribLocation(pr, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
            const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
            gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, image);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);   // 左右はつながる
            const u = (n) => gl.getUniformLocation(pr, n);
            const U = { res: u('res'), c: u('c'), R: u('R'), lon0: u('lon0'), lat0: u('lat0'), gain: u('gain') };
            gl.uniform1i(u('tex'), 0);
            return {
                lost: () => gl.isContextLost(),
                // v: { w, h（描く大きさ。px）, cx, cy（球の中心。px）, R（半径。px）, lon0, lat0（見ている中心。ラジアン） }
                draw(v) {
                    gl.viewport(0, 0, v.w, v.h);
                    gl.uniform2f(U.res, v.w, v.h); gl.uniform2f(U.c, v.cx, v.cy); gl.uniform1f(U.R, v.R);
                    gl.uniform1f(U.lon0, v.lon0); gl.uniform1f(U.lat0, v.lat0); gl.uniform1f(U.gain, 1.15);
                    gl.drawArrays(gl.TRIANGLES, 0, 3);
                },
            };
        } catch (e) { return null; }
    }
    return { create };
})();
