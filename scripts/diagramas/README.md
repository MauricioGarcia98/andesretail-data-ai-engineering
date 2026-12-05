# Diagramas: cómo se generan (y cómo editarlos)

Hay **dos estilos**, a propósito:

| Estilo | Para qué | Herramienta | Archivos |
|---|---|---|---|
| **Excalidraw** (a mano alzada) | Explicar ideas: capas, incidente, problemas, quién dispara a quién | `xb.py` arma la escena en Python; `render.py` la exporta con el **exportador oficial** de Excalidraw en Chrome headless | `docs/diagramas/d*.excalidraw/.png/.svg` |
| **Íconos oficiales** | La foto "seria" de la arquitectura para el README y LinkedIn | librería [`diagrams`](https://diagrams.mingrammer.com) (Graphviz) | `docs/diagramas/arquitectura_azure.png/.svg` |

**¿Por qué código y no dibujar a mano?** Los diagramas viven junto al código y cambian con él (un PR que agrega una tabla actualiza el diagrama en el mismo commit). Igual se pueden **editar a mano**: arrastrá cualquier `.excalidraw` a [excalidraw.com](https://excalidraw.com).

## Regenerar
```bash
cd scripts/diagramas
npm install                                  # exportador + fuente Virgil
pip install playwright diagrams && sudo apt-get install -y graphviz
for d in d1_medallion d2_inc04 d3_problemas d4_orquestacion; do
  python $d.py && python render.py out/$d.excalidraw ../../docs/diagramas/$d
done
python arquitectura.py && mv arquitectura_azure.* ../../docs/diagramas/
```

## Tropiezos (para que no te pasen)
- **Fuente:** sin la fuente Virgil, Chrome cae en una serif y el dibujo pierde el estilo. `render.py` la embebe en base64 desde `node_modules`.
- **Texto multilínea corrido hacia arriba:** `@excalidraw/utils` 0.1.x apoya la última línea en el `baseline`. `render.py` compensa (n−1) líneas. Lo calibré con una escena de prueba de 1 a 4 líneas.
- **Texto ligado a cajas (`containerId`):** con este exportador quedaba desalineado; se usa texto libre centrado a mano.
