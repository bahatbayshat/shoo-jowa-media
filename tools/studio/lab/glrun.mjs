// glrun.mjs: render one gl-transitions GLSL transition between two frame sequences, headless, through
// Chrome's WebGL (SwiftShader on this no-GPU box). gl-transitions: MIT, /home/claude/ext/motion/gl-transitions/repo.
//
//   node glrun.mjs <transition.glsl> <fromDir> <toDir> <outDir> <nFrames> [jsonParams] [easing]
//
// fromDir/toDir hold f0001.jpg ... (the last N frames of shot A, the first N of shot B). Frame i uses
// progress = ease(i/(n-1)). Output: outDir/t0001.png ... at the input size. Params override "uniform x; // = v".
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
const require = createRequire("/home/claude/hf/node_modules/");
const puppeteer = require("puppeteer-core");

const [glslPath, fromDir, toDir, outDir, nStr, paramStr = "{}", easing = "linear"] = process.argv.slice(2);
const n = parseInt(nStr, 10);
const params = JSON.parse(paramStr);
const src = fs.readFileSync(glslPath, "utf8");

// collect uniforms with defaults: "uniform vec2 direction; // = vec2(-1.0, 0.0)"
const uniforms = [];
for (const m of src.matchAll(/uniform\s+(float|int|bool|vec2|vec3|vec4|ivec2)\s+(\w+)\s*;\s*(?:\/\/\s*=\s*(.+))?/g)) {
  let def = (m[3] || "").trim();
  let v = params[m[2]];
  if (v === undefined) {
    if (/^(vec|ivec)/.test(def)) v = def.replace(/^[a-z0-9]+\(/, "").replace(/\)\s*$/, "").split(",").map(Number);
    else if (def === "true" || def === "false") v = def === "true";
    else v = def === "" ? 0 : Number(def);
    if (Array.isArray(v) && m[1].startsWith("vec") && v.length === 1) v = Array(+m[1].slice(-1)).fill(v[0]);
  }
  uniforms.push({ type: m[1], name: m[2], value: v });
}
const files = (d) => fs.readdirSync(d).filter((f) => /\.(jpg|png)$/.test(f)).sort();
const A = files(fromDir), B = files(toDir);
fs.mkdirSync(outDir, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: process.env.HYPERFRAMES_CHROME_PATH || "/usr/bin/google-chrome",
  headless: true,
  args: ["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
});
const page = await browser.newPage();
const img0 = fs.readFileSync(path.join(fromDir, A[0]));
const dim = await page.evaluate(async (b64) => {
  const im = new Image(); im.src = "data:image/jpeg;base64," + b64; await im.decode(); return [im.naturalWidth, im.naturalHeight];
}, img0.toString("base64"));
const [W, H] = dim;
await page.setContent(`<canvas id=c width=${W} height=${H}></canvas>`);
const ok = await page.evaluate((src, uniforms, W, H) => {
  const gl = document.getElementById("c").getContext("webgl", { preserveDrawingBuffer: true, premultipliedAlpha: false });
  if (!gl) return "no webgl";
  const vs = `attribute vec2 p; varying vec2 _uv; void main(){ gl_Position=vec4(p,0.,1.); _uv=vec2(.5,.5)*(p+vec2(1.)); }`;
  const fs = `precision highp float; varying vec2 _uv; uniform sampler2D from, to; uniform float progress, ratio, _fromR, _toR;
    vec4 getFromColor(vec2 uv){ return texture2D(from, vec2(uv.x, 1.0-uv.y)); }
    vec4 getToColor(vec2 uv){ return texture2D(to, vec2(uv.x, 1.0-uv.y)); }
    ${src}
    void main(){ gl_FragColor = transition(_uv); }`;
  const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o);
    if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
  const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, fs));
  gl.linkProgram(pr); if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return gl.getProgramInfoLog(pr);
  gl.useProgram(pr);
  const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  for (const u of uniforms) {
    const l = gl.getUniformLocation(pr, u.name); if (!l) continue;
    const v = u.value;
    if (u.type === "float") gl.uniform1f(l, v); else if (u.type === "int" || u.type === "bool") gl.uniform1i(l, +v);
    else if (u.type === "vec2") gl.uniform2fv(l, v); else if (u.type === "vec3") gl.uniform3fv(l, v);
    else if (u.type === "vec4") gl.uniform4fv(l, v); else if (u.type === "ivec2") gl.uniform2iv(l, v);
  }
  gl.uniform1f(gl.getUniformLocation(pr, "ratio"), W / H);
  const mk = (unit, name) => { const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.uniform1i(gl.getUniformLocation(pr, name), unit); return t; };
  window._gl = { gl, pr, tf: mk(0, "from"), tt: mk(1, "to") };
  return "ok";
}, src, uniforms, W, H);
if (ok !== "ok") { console.error("shader:", ok); await browser.close(); process.exit(1); }

const ease = { linear: (x) => x, inout: (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
  expo: (x) => (x === 0 ? 0 : x === 1 ? 1 : x < 0.5 ? Math.pow(2, 20 * x - 10) / 2 : (2 - Math.pow(2, -20 * x + 10)) / 2) }[easing];
const t0 = Date.now();
for (let i = 0; i < n; i++) {
  const a = fs.readFileSync(path.join(fromDir, A[Math.min(i, A.length - 1)])).toString("base64");
  const b = fs.readFileSync(path.join(toDir, B[Math.min(i, B.length - 1)])).toString("base64");
  const p = n === 1 ? 1 : ease(i / (n - 1));
  const png = await page.evaluate(async (a, b, p) => {
    const { gl, pr, tf, tt } = window._gl;
    const load = async (b64) => { const im = new Image(); im.src = "data:image/jpeg;base64," + b64; await im.decode(); return im; };
    const [ia, ib] = await Promise.all([load(a), load(b)]);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tf); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, ia);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, tt); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, ib);
    gl.uniform1f(gl.getUniformLocation(pr, "progress"), p);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
    return document.getElementById("c").toDataURL("image/png").slice(22);
  }, a, b, p);
  fs.writeFileSync(path.join(outDir, `t${String(i + 1).padStart(4, "0")}.png`), Buffer.from(png, "base64"));
}
console.log(JSON.stringify({ frames: n, size: [W, H], seconds: (Date.now() - t0) / 1000 }));
await browser.close();
