const fs = require('fs');

let c = fs.readFileSync('App.jsx', 'utf8');

const oldCssStart = "@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=Space+Mono:wght@400;700&display=swap');\\n*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}\\n:root{\\n  --bg:#06090f;--bg1:#0b1017;--bg2:#101822;--bg3:#16212e;--bg4:#1d2d3f;\\n  --teal:#0af0c0;--amber:#ffb830;--red:#ff4560;--blue:#3d8eff;--green:#22c55e;\\n  --t0:#dff0ea;--t1:#7aada0;--t2:#3d6860;\\n  --line:rgba(10,240,192,0.1);--line2:rgba(10,240,192,0.2);\\n  --sans:'Space Grotesk',sans-serif;--mono:'Space Mono',monospace;\\n}";

const newCssStart = "@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=Space+Mono:wght@400;700&display=swap');\\n*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}\\n:root{\\n  --bg:#06090f;--bg1:#0b1017;--bg2:#101822;--bg3:#16212e;--bg4:#1d2d3f;\\n  --bg1-rgb:11,16,23;--bg2-rgb:16,24,34;\\n  --teal:#0af0c0;--teal-rgb:10,240,192;--teal-hover:#00ffe0;\\n  --amber:#ffb830;--amber-rgb:255,184,48;\\n  --red:#ff4560;--red-rgb:255,69,96;\\n  --blue:#3d8eff;--blue-rgb:61,142,255;\\n  --green:#22c55e;\\n  --t0:#dff0ea;--t1:#7aada0;--t2:#3d6860;\\n  --line:rgba(var(--teal-rgb),0.1);--line2:rgba(var(--teal-rgb),0.2);\\n  --sans:'Space Grotesk',sans-serif;--mono:'Space Mono',monospace;\\n}\\n:root[data-theme='light']{\\n  --bg:#f8fafc;--bg1:#ffffff;--bg2:#f1f5f9;--bg3:#e2e8f0;--bg4:#cbd5e1;\\n  --bg1-rgb:255,255,255;--bg2-rgb:241,245,249;\\n  --teal:#0d9488;--teal-rgb:13,148,136;--teal-hover:#14b8a6;\\n  --amber:#d97706;--amber-rgb:217,119,6;\\n  --red:#e11d48;--red-rgb:225,29,72;\\n  --blue:#2563eb;--blue-rgb:37,99,235;\\n  --green:#16a34a;\\n  --t0:#0f172a;--t1:#334155;--t2:#64748b;\\n  --line:rgba(var(--teal-rgb),0.15);--line2:rgba(var(--teal-rgb),0.25);\\n}";

c = c.replace(oldCssStart, newCssStart);

c = c.split('10,240,192').join('var(--teal-rgb)');
c = c.split('255,184,48').join('var(--amber-rgb)');
c = c.split('255,69,96').join('var(--red-rgb)');
c = c.split('61,142,255').join('var(--blue-rgb)');
c = c.split('11,16,23').join('var(--bg1-rgb)');
c = c.split('16,24,34').join('var(--bg2-rgb)');
c = c.split('#00ffe0').join('var(--teal-hover)');
c = c.split('#06090f').join('var(--bg)');
c = c.split('#0d1520').join('var(--bg2)');

c = c.replace('.qr-overlay:hover{background:rgba(var(--bg1-rgb),.7)}', '.qr-overlay:hover{background:rgba(var(--bg1-rgb),.7)}');

const oldAppStart = "export default function App() {\\n  const [tab, setTab] = useState(\\"rp\\");";
const newAppStart = "export default function App() {\\n  const [darkMode, setDarkMode] = useState(true);\\n  \\n  useEffect(() => {\\n    document.documentElement.setAttribute('data-theme', darkMode ? 'dark' : 'light');\\n  }, [darkMode]);\\n\\n  const [tab, setTab] = useState(\\"rp\\");";

c = c.replace(oldAppStart, newAppStart);

const oldNav = "<div className=\\"ws-pill\\">\\n          {gw.live ? <span className=\\"live-dot\\" /> : <span className=\\"dead-dot\\" />}";
const newNav = "<div className=\\"ws-pill\\">\\n          <button onClick={() => setDarkMode(!darkMode)} style={{background:'transparent', border:'1px solid var(--line2)', color:'var(--t1)', borderRadius:'5px', padding:'4px 8px', fontSize:'10px', cursor:'pointer', marginRight:'12px', display:'flex', alignItems:'center', gap:'4px', fontFamily:'var(--sans)', fontWeight:600}}>\\n            {darkMode ? '☀️ Light' : '🌙 Dark'}\\n          </button>\\n          {gw.live ? <span className=\\"live-dot\\" /> : <span className=\\"dead-dot\\" />}";

c = c.replace(oldNav, newNav);

fs.writeFileSync('App.jsx', c);
