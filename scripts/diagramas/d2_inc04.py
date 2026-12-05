from xb import Scene
s = Scene()
s.text(40, 10, "Simulacro INC-04 · Alguien rota la clave de Event Hubs (5-dic-2026, prod)", size=32)
s.text(40, 58, "De la rotura a la recuperación en ~15 minutos, sin perder una sola venta. Cada paso tiene captura en docs/img/f5_*.", size=18, color="#495057")
W, H, Y, G = 270, 200, 130, 40
pasos = [
    ("1 · PROVOCAR\n17:01\n\nPortal → Event Hubs\n→ databricks-listen\n→ Regenerate primary key", "rojo"),
    ("2 · DETECTAR\n17:04  (+3 min)\n\nAirflow: up_for_retry\n'An unexpected error\noccurred' 🤔", "naranja"),
    ("3 · ENCONTRAR\nel error real\n\nDatabricks → bronze_pos\n→ celda en rojo:\nSaslAuthentication", "amarillo"),
    ("4 · DIAGNOSTICAR\ncon IA  (40 s)\n\nagente → failed_runs\n+ runbook('SaslAuth…')\n→ cita INC-04", "violeta"),
    ("5 · ARREGLAR\n17:11  (1 min)\n\naz keyvault secret set\n(nueva versión,\nsin mostrar el valor)", "azul"),
    ("6 · VERIFICAR\n17:15\n\nintento 1 ✗ → intento 2 ✓\nsin redeploy\ncheckpoint = 0 pérdidas", "verde"),
]
bx = []
for i, (t, c) in enumerate(pasos):
    bx.append(s.box(40 + i * (W + G), Y, W, H, t, c, size=17, bold=(i in (3,))))
for a, b in zip(bx, bx[1:]):
    s.arrow(a, b)
# por qué / lecciones
s.frame_rect(40, 380, 900, 260, "¿Por qué no se perdió nada?", "verde")
s.text(60, 425, "• Event Hubs guarda los eventos 7 días: el broker es el 'colchón'.\n• El streaming guarda el offset en un checkpoint: retoma donde quedó.\n• Databricks lee el secreto de Key Vault en CADA corrida → arreglar\n  el secreto alcanza, no hay que redeployar código.\n• El notebook escribe str(error) en ops.job_runs → la IA lo puede leer.", size=19)
s.frame_rect(980, 380, 920, 260, "Lo que el simulacro destapó (y se arregló)", "rojo")
s.text(1000, 425, "• P-29: el runbook usaba $KV pero la variable se llama $KEYVAULT.\n  Un runbook no está terminado hasta que alguien lo ejecuta.\n• Airflow y la UI de Databricks esconden el error real\n  ('unexpected error'): hay que bajar 3 niveles.\n• Prevención: rotar con 2 claves, o mejor, identidad administrada.", size=19)
s.save("out/d2_inc04.excalidraw")
