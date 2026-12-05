"""Mini constructor de escenas Excalidraw (cajas con texto, flechas con etiqueta, títulos)."""
import json
import random

PALETA = {  # fondo, borde
    "azul": ("#a5d8ff", "#1971c2"), "verde": ("#b2f2bb", "#2f9e44"), "amarillo": ("#ffec99", "#f08c00"),
    "rojo": ("#ffc9c9", "#e03131"), "violeta": ("#d0bfff", "#6741d9"), "gris": ("#e9ecef", "#495057"),
    "naranja": ("#ffd8a8", "#e8590c"), "bronce": ("#e6c9a8", "#8a5a2b"), "plata": ("#dee2e6", "#495057"),
    "oro": ("#ffe066", "#e67700"), "celeste": ("#c5f6fa", "#0c8599"), "blanco": ("#ffffff", "#1e1e1e"),
}


class Scene:
    def __init__(self):
        self.els = []
        self._n = 0

    def _id(self, p):
        self._n += 1
        return f"{p}{self._n}"

    def _base(self, t, x, y, w, h, **kw):
        e = dict(id=kw.pop("id", None) or self._id(t[:2]), type=t, x=x, y=y, width=w, height=h, angle=0,
                 strokeColor="#1e1e1e", backgroundColor="transparent", fillStyle="hachure", strokeWidth=2,
                 strokeStyle="solid", roughness=1, opacity=100, groupIds=[], frameId=None, roundness=None,
                 seed=random.randint(1, 10**9), version=1, versionNonce=random.randint(1, 10**9),
                 isDeleted=False, boundElements=[], updated=1, link=None, locked=False)
        e.update(kw)
        self.els.append(e)
        return e

    def text(self, x, y, s, size=20, color="#1e1e1e", align="left", w=None, family=1, container=None):
        lines = s.split("\n")
        w = w or max(len(l) for l in lines) * size * 0.62
        h = len(lines) * size * 1.25
        # @excalidraw/utils 0.1.x apoya la ÚLTIMA línea en `baseline` y dibuja las anteriores hacia arriba:
        # se compensa corriendo el elemento (n-1) líneas hacia abajo (calibrado con out/cal.svg).
        self._shift = (len(lines) - 1) * size * 1.25
        return self._base("text", x, y, w, h, text=s, originalText=s, fontSize=size, fontFamily=family,
                          textAlign=align, verticalAlign="middle" if container else "top",
                          containerId=container, lineHeight=1.25, baseline=int(size * 0.9), strokeColor=color,
                          autoResize=True)

    def _fix(self, t):
        t["y"] += self._shift
        return t

    def box(self, x, y, w, h, s, color="azul", size=18, shape="rectangle", fill="solid", dashed=False, bold=False):
        bg, st = PALETA[color]
        r = self._base(shape, x, y, w, h, backgroundColor=bg, strokeColor=st, fillStyle=fill,
                       strokeWidth=3 if bold else 2, strokeStyle="dashed" if dashed else "solid",
                       roundness={"type": 3} if shape == "rectangle" else None)
        t = self.text(x + 5, y, s, size=size, align="center", w=w - 10)
        t["y"] = y + (h - t["height"]) / 2
        return r

    def arrow(self, a, b, label=None, color="#1e1e1e", dashed=False, side=("r", "l"), size=15, bend=0):
        def pt(e, s):
            x, y, w, h = e["x"], e["y"], e["width"], e["height"]
            return {"r": (x + w, y + h / 2), "l": (x, y + h / 2), "t": (x + w / 2, y), "b": (x + w / 2, y + h)}[s]
        (x1, y1), (x2, y2) = pt(a, side[0]), pt(b, side[1])
        pts = [[0, 0], [(x2 - x1) / 2, (y2 - y1) / 2 + bend], [x2 - x1, y2 - y1]] if bend else [[0, 0], [x2 - x1, y2 - y1]]
        ar = self._base("arrow", x1, y1, abs(x2 - x1), abs(y2 - y1), points=pts, strokeColor=color,
                        strokeStyle="dashed" if dashed else "solid", roundness={"type": 2},
                        startBinding={"elementId": a["id"], "focus": 0, "gap": 6},
                        endBinding={"elementId": b["id"], "focus": 0, "gap": 6},
                        startArrowhead=None, endArrowhead="arrow", lastCommittedPoint=None)
        a["boundElements"].append({"id": ar["id"], "type": "arrow"})
        b["boundElements"].append({"id": ar["id"], "type": "arrow"})
        if label:
            t = self.text(0, 0, label, size=size, align="center", color=color)
            t["x"], t["y"] = x1 + (x2 - x1) / 2 - t["width"] / 2, y1 + (y2 - y1) / 2 + bend - t["height"] / 2
        return ar

    def frame_rect(self, x, y, w, h, title, color="gris", size=22):
        bg, st = PALETA[color]
        self._base("rectangle", x, y, w, h, strokeColor=st, backgroundColor=bg, fillStyle="solid",
                   opacity=35, strokeStyle="dashed", roundness={"type": 3})
        self.text(x + 14, y + 8, title, size=size, color=st)

    def save(self, path):
        doc = {"type": "excalidraw", "version": 2, "source": "andesretail-labs",
               "elements": self.els, "appState": {"viewBackgroundColor": "#ffffff", "gridSize": None}, "files": {}}
        with open(path, "w") as f:
            json.dump(doc, f, ensure_ascii=False)
        return doc
