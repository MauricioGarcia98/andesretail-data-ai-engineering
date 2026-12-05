"""Renderiza archivos .excalidraw a SVG y PNG con el exportador oficial (@excalidraw/utils) en Chrome headless.

Uso: python render.py entrada.excalidraw salida_sin_extension
"""
import base64
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

BUNDLE = pathlib.Path(__file__).parent / "node_modules/@excalidraw/utils/dist/excalidraw-utils.min.js"
FONTS = pathlib.Path(__file__).parent / "node_modules/@excalidraw/excalidraw/dist/excalidraw-assets"


def font_css():
    css = ""
    for fam, f in [("Virgil", "Virgil.woff2"), ("Cascadia", "Cascadia.woff2")]:
        b64 = base64.b64encode((FONTS / f).read_bytes()).decode()
        css += f"@font-face{{font-family:'{fam}';src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
    return css


def render(src: str, out: str, scale: float = 1.5):
    scene = json.loads(pathlib.Path(src).read_text())
    export = json.loads(json.dumps(scene))
    for e in export["elements"]:   # compensación de @excalidraw/utils 0.1.x (ver xb.py)
        if e["type"] == "text":
            e["y"] += (e["text"].count("\n")) * e["fontSize"] * 1.25
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        page = b.new_page(device_scale_factor=scale)
        page.set_content("<html><body style='margin:0;background:#fff'><div id=o></div></body></html>")
        page.add_style_tag(content=font_css())
        page.evaluate("document.fonts.load('20px Virgil')")
        page.add_script_tag(content=BUNDLE.read_text())
        svg = page.evaluate("""async (scene) => {
            const s = await ExcalidrawUtils.exportToSvg({elements: scene.elements,
                appState: {exportBackground: true, viewBackgroundColor: '#ffffff', exportWithDarkMode: false},
                files: null, exportPadding: 30});
            await document.fonts.ready;
            document.getElementById('o').appendChild(s);
            return s.outerHTML; }""", export)
        pathlib.Path(out + ".svg").write_text(svg)
        page.wait_for_timeout(500)
        page.locator("#o svg").screenshot(path=out + ".png")
        b.close()


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
