from typing import Literal

Theme = Literal["dark", "light"]

_STYLE = """
<style>
  :root { --bg:#f3f5f8; --fg:#14171f; --muted:#5d6577; --accent:#059669; --track:#dfe3ea; }
  :root[data-theme="dark"] { --bg:#0a0b0e; --fg:#f1f3f7; --muted:#9096a6; --accent:#34d399; --track:#23262f; }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme]) { --bg:#0a0b0e; --fg:#f1f3f7; --muted:#9096a6; --accent:#34d399; --track:#23262f; }
  }
  html,body { height:100%; margin:0; background:var(--bg); color:var(--fg);
    font:15px "Segoe UI Variable Text","Segoe UI",system-ui,sans-serif; overflow:hidden; }
  body { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:22px; }
  .logo { width:72px; height:72px; }
  .logo path { stroke:var(--accent); stroke-width:6; fill:none; stroke-linecap:round; stroke-linejoin:round;
    stroke-dasharray:200; animation:beat 1.6s ease-in-out infinite; }
  @keyframes beat { 0%{stroke-dashoffset:200} 60%,100%{stroke-dashoffset:0} }
  h1 { margin:0; font-size:22px; font-weight:650; letter-spacing:-.01em; }
  .status { color:var(--muted); font-size:13px; }
  .bar { width:140px; height:4px; border-radius:4px; background:var(--track); overflow:hidden; }
  .bar i { display:block; width:40%; height:100%; border-radius:4px; background:var(--accent);
    animation:slide 1.2s ease-in-out infinite; }
  @keyframes slide { 0%{margin-left:-40%} 100%{margin-left:100%} }
  .drag { position:fixed; inset:0 0 auto 0; height:48px; }
  button { font:inherit; font-weight:600; padding:8px 20px; border-radius:10px; border:0;
    background:var(--accent); color:var(--bg); cursor:pointer; }
  @media (prefers-reduced-motion: reduce) { .logo path, .bar i { animation:none; } .logo path { stroke-dashoffset:0; } }
</style>
"""

_DRAG = """
<div class="drag"></div>
<script>
  document.querySelector(".drag").addEventListener("mousedown", function (down) {
    if (down.button !== 0) return;
    function stop() { removeEventListener("mousemove", move); removeEventListener("mouseup", stop); }
    function move(e) {
      if (Math.hypot(e.screenX - down.screenX, e.screenY - down.screenY) < 4) return;
      stop();
      window.pywebview && window.pywebview.api.window_begin_drag();
    }
    addEventListener("mousemove", move);
    addEventListener("mouseup", stop);
  });
</script>
"""

_LOGO = '<svg class="logo" viewBox="0 0 80 80"><path d="M6 44 H22 L30 18 L44 62 L52 36 H74"/></svg>'


def _head(theme: Theme | None) -> str:
    attribute = f' data-theme="{theme}"' if theme else ""
    return f'<!doctype html><html{attribute}><meta charset="utf-8"><title>Uptime</title>{_STYLE}'


def build_loading_html(theme: Theme | None) -> str:
    return (
        f'{_head(theme)}{_DRAG}{_LOGO}<h1>Uptime</h1><div class="bar"><i></i></div>'
        '<div class="status">Starting…</div>'
    )


def build_error_html(theme: Theme | None) -> str:
    return (
        f'{_head(theme)}{_DRAG}{_LOGO}<h1>Uptime</h1>'
        '<div class="status">Uptime could not start. Please restart it.</div>'
        '<button onclick="pywebview.api.window_close()">Close</button>'
    )
