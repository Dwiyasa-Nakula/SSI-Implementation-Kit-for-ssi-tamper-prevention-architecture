import sys

with open('App.jsx', 'r', encoding='utf-8') as f:
    c = f.read()

import re

# CSS replace
new_css = """@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=Space+Mono:wght@400;700&display=swap');
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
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
}"""

c = re.sub(r"@import url\('https://fonts.googleapis.com[^}]+}", new_css, c)

# Color variables replacements
c = re.sub(r'10,\s*240,\s*192', 'var(--teal-rgb)', c)
c = re.sub(r'255,\s*184,\s*48', 'var(--amber-rgb)', c)
c = re.sub(r'255,\s*69,\s*96', 'var(--red-rgb)', c)
c = re.sub(r'61,\s*142,\s*255', 'var(--blue-rgb)', c)
c = re.sub(r'11,\s*16,\s*23', 'var(--bg1-rgb)', c)
c = re.sub(r'16,\s*24,\s*34', 'var(--bg2-rgb)', c)
c = re.sub(r'#00ffe0', 'var(--teal-hover)', c)
c = re.sub(r'#06090f', 'var(--bg)', c)
c = re.sub(r'#0d1520', 'var(--bg2)', c)

# Fix hover
c = c.replace('.qr-overlay:hover{background:rgba(var(--bg1-rgb),.7)}', '.qr-overlay:hover{background:rgba(var(--bg1-rgb),.7)}')

# Update App component
app_code = """export default function App() {
  const [darkMode, setDarkMode] = useState(true);
  
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  const [tab, setTab] = useState("rp");   // start on RP to demo the portal first"""

c = c.replace("""export default function App() {
  const [tab, setTab] = useState("rp");   // start on RP to demo the portal first""", app_code)

nav_code = """<div className="ws-pill">
          <button onClick={() => setDarkMode(!darkMode)} style={{background:'transparent', border:'1px solid var(--line2)', color:'var(--t1)', borderRadius:'5px', padding:'4px 8px', fontSize:'10px', cursor:'pointer', marginRight:'12px', display:'flex', alignItems:'center', gap:'4px', fontFamily:'var(--sans)', fontWeight:600}}>
            {darkMode ? '☀️ Light' : '🌙 Dark'}
          </button>
          {gw.live ? <span className="live-dot" /> : <span className="dead-dot" />}"""

c = c.replace("""<div className="ws-pill">
          {gw.live ? <span className="live-dot" /> : <span className="dead-dot" />}""", nav_code)

with open('App.jsx', 'w', encoding='utf-8') as f:
    f.write(c)
