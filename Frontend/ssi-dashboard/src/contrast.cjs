const fs = require('fs');
let c = fs.readFileSync('App.jsx', 'utf8');

const newRoot = `:root{
  --bg:#06090f;--bg1:#0b1017;--bg2:#101822;--bg3:#16212e;--bg4:#1d2d3f;
  --bg1-rgb:11,16,23;--bg2-rgb:16,24,34;
  --teal:#0af0c0;--teal-rgb:10,240,192;--teal-hover:#00ffe0;
  --amber:#ffb830;--amber-rgb:255,184,48;
  --red:#ff4560;--red-rgb:255,69,96;
  --blue:#3d8eff;--blue-rgb:61,142,255;
  --green:#22c55e;
  --t0:#ffffff;--t1:#cbd5e1;--t2:#94a3b8;
  --line:rgba(var(--teal-rgb),0.15);--line2:rgba(var(--teal-rgb),0.3);
  --sans:'Space Grotesk',sans-serif;--mono:'Space Mono',monospace;
}
:root[data-theme='light']{
  --bg:#f4f4f5;--bg1:#ffffff;--bg2:#e4e4e7;--bg3:#d4d4d8;--bg4:#a1a1aa;
  --bg1-rgb:255,255,255;--bg2-rgb:228,228,231;
  --teal:#0f766e;--teal-rgb:15,118,110;--teal-hover:#115e59;
  --amber:#b45309;--amber-rgb:180,83,9;
  --red:#be123c;--red-rgb:190,18,60;
  --blue:#1d4ed8;--blue-rgb:29,78,216;
  --green:#15803d;
  --t0:#09090b;--t1:#3f3f46;--t2:#52525b;
  --line:rgba(0,0,0,0.12);--line2:rgba(0,0,0,0.22);
}`;

// Replace the two :root blocks
c = c.replace(/:root\{[\s\S]*?:root\[data-theme='light'\]\{[\s\S]*?\n\}/, newRoot);

// Bumping font sizes by +1px globally in CSS
const cssStart = c.indexOf('const S = `');
const cssEnd = c.indexOf('`;', cssStart);
if (cssStart > -1 && cssEnd > -1) {
  let cssPart = c.substring(cssStart, cssEnd);
  cssPart = cssPart.replace(/font-size:(\d+)px/g, (m, size) => {
    return 'font-size:' + (parseInt(size) + 1) + 'px';
  });
  c = c.substring(0, cssStart) + cssPart + c.substring(cssEnd);
}

// Bumping inline font sizes in JSX components
c = c.replace(/fontSize:\s*(\d+)/g, (m, size) => {
  return 'fontSize: ' + (parseInt(size) + 1);
});

fs.writeFileSync('App.jsx', c);
