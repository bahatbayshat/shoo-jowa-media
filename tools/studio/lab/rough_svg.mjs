// rough_svg.mjs: hand-drawn SVG paths from roughjs (MIT, /home/claude/ext/motion/roughjs), deterministic by seed.
//   node rough_svg.mjs '<json>'   json = {"seed":7,"shapes":[{"kind":"circle","args":[x,y,d],"opts":{...}}, ...]}
// kinds: circle(x,y,d) ellipse(x,y,w,h) line(x1,y1,x2,y2) linearPath([[x,y],...]) curve([[x,y],...]) arc(x,y,w,h,a0,a1,closed)
// Prints [[d, d2, ...] per shape]: each shape may come out as 1-2 strokes (rough draws a double line by default).
import { createRequire } from "node:module";
const require = createRequire("/home/claude/ext/motion/roughjs/package/");
const rough = require("/home/claude/ext/motion/roughjs/package/bundled/rough.cjs.js");
const spec = JSON.parse(process.argv[2]);
const gen = rough.generator();
const out = spec.shapes.map((s, i) => {
  const opts = { seed: (spec.seed || 1) + i * 17, roughness: 1.2, bowing: 1.2, disableMultiStroke: false, preserveVertices: false, ...s.opts };
  const dr = gen[s.kind](...s.args, opts);
  return gen.toPaths(dr).filter((p) => p.fill === "none" || !p.fill || p.fill === undefined).map((p) => p.d);
});
process.stdout.write(JSON.stringify(out));
