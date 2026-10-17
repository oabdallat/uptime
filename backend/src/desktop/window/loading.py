"""Inline pages shown while the backend boots, so the window can open at once."""

_STYLE = """
<style>
  :root { --bg:#f8fafc; --fg:#0f172a; --muted:#64748b; --accent:#22c55e; }
  @media (prefers-color-scheme: dark) { :root { --bg:#0b1220; --fg:#e2e8f0; --muted:#94a3b8; } }
  html,body { height:100%; margin:0; background:var(--bg); color:var(--fg);
    font:15px "Segoe UI",system-ui,sans-serif; overflow:hidden; }
  body { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:22px; }
  .logo { width:72px; height:72px; }
  .logo path { stroke:var(--accent); stroke-width:6; fill:none; stroke-linecap:round; stroke-linejoin:round;
    stroke-dasharray:200; animation:beat 1.6s ease-in-out infinite; }
  @keyframes beat { 0%{stroke-dashoffset:200} 60%,100%{stroke-dashoffset:0} }
  h1 { margin:0; font-size:22px; font-weight:600; letter-spacing:.5px; }
  .status { color:var(--muted); font-size:13px; }
  .bar { width:140px; height:3px; border-radius:2px; background:color-mix(in srgb,var(--muted) 25%,transparent); overflow:hidden; }
  .bar i { display:block; width:40%; height:100%; background:var(--accent); animation:slide 1.2s ease-in-out infinite; }
  @keyframes slide { 0%{margin-left:-40%} 100%{margin-left:100%} }
  button { font:inherit; padding:6px 18px; border-radius:6px; border:1px solid var(--muted);
    background:transparent; color:var(--fg); cursor:pointer; }
</style>
"""

_LOGO = '<svg class="logo" viewBox="0 0 80 80"><path d="M6 44 H22 L30 18 L44 62 L52 36 H74"/></svg>'

LOADING_HTML = f"""<!doctype html><meta charset="utf-8"><title>Uptime</title>{_STYLE}
{_LOGO}<h1>Uptime</h1><div class="bar"><i></i></div><div class="status">Starting…</div>"""

ERROR_HTML = f"""<!doctype html><meta charset="utf-8"><title>Uptime</title>{_STYLE}
{_LOGO}<h1>Uptime</h1>
<div class="status">Uptime could not start. Please restart it.</div>
<button onclick="pywebview.api.window_close()">Close</button>"""
