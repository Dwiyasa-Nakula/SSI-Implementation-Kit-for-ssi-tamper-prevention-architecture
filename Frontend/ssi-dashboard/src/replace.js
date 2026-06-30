const fs = require('fs');

let c = fs.readFileSync('App.jsx', 'utf8');

c = c.replace(/:root\\{[^}]+\\}/, \`:root{
  --bg:#06090f;--bg1:#0b1017;--bg2:#101822;--bg3:#16212e;--bg4:#1d2d3f;
  --bg1-rgb:11,16,23;--bg2-rgb:16,24,34;
  --teal:#0af0c0;--teal-rgb:10,240,192;--teal-hover:#00ffe0;
  --amber:#ffb830;--amber-rgb:255,184,48;
  --red:#ff4560;--red-rgb:255,69,96;
  --blue:#3d8eff;--blue-rgb:61,142,255;
  --green:#22c55e;
  --t0:#dff0ea;--t1:#7aada0;--t2:#3d6860;
  --line:rgba(var(--teal-rgb),0.1);--line2:rgba(var(--teal-rgb),0.2);
  --sans:'Space Grotesk',sans-serif;--mono:'Space Mono',monospace;
}
:root[data-theme='light']{
  --bg:#f8fafc;--bg1:#ffffff;--bg2:#f1f5f9;--bg3:#e2e8f0;--bg4:#cbd5e1;
  --bg1-rgb:255,255,255;--bg2-rgb:241,245,249;
  --teal:#0d9488;--teal-rgb:13,148,136;--teal-hover:#14b8a6;
  --amber:#d97706;--amber-rgb:217,119,6;
  --red:#e11d48;--red-rgb:225,29,72;
  --blue:#2563eb;--blue-rgb:37,99,235;
  --green:#16a34a;
  --t0:#0f172a;--t1:#334155;--t2:#64748b;
  --line:rgba(var(--teal-rgb),0.15);--line2:rgba(var(--teal-rgb),0.25);
}\`);

c = c.replace(/10,\\s*240,\\s*192/g, 'var(--teal-rgb)');
c = c.replace(/255,\\s*184,\\s*48/g, 'var(--amber-rgb)');
c = c.replace(/255,\\s*69,\\s*96/g, 'var(--red-rgb)');
c = c.replace(/61,\\s*142,\\s*255/g, 'var(--blue-rgb)');
c = c.replace(/11,\\s*16,\\s*23/g, 'var(--bg1-rgb)');
c = c.replace(/16,\\s*24,\\s*34/g, 'var(--bg2-rgb)');
c = c.replace(/#00ffe0/g, 'var(--teal-hover)');
c = c.replace(/#06090f/g, 'var(--bg)');
c = c.replace(/#0d1520/g, 'var(--bg2)');

// Fix button text color for light mode on QR overlay
c = c.replace('.qr-overlay:hover{background:rgba(11,16,23,.7)}', '.qr-overlay:hover{background:rgba(var(--bg1-rgb),.7)}');

// We also need to add the dark mode toggle.
c = c.replace(
  /<div className="ws-pill">/,
  \`<button onClick={() => setDarkMode(!darkMode)} style={{background:'transparent', border:'1px solid var(--line2)', color:'var(--t1)', borderRadius:'5px', padding:'4px 8px', fontSize:'10px', cursor:'pointer', marginRight:'12px', display:'flex', alignItems:'center', gap:'4px', fontFamily:'var(--sans)', fontWeight:600}}>
          {darkMode ? '☀️ Light' : '🌙 Dark'}
        </button>
        <div className="ws-pill">\`
);

c = c.replace(
  /export default function App\\(\\)\\s*\\{/,
  \`export default function App() {
  const [darkMode, setDarkMode] = useState(true);
  
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);
\`
);

fs.writeFileSync('App.jsx', c);
