from xb import Scene
s = Scene()
s.text(40, 10, "30 problemas reales en 1 proyecto · y casi ninguno era 'de la herramienta'", size=32)
s.text(40, 58, "Todos documentados en docs/bitacora/PROBLEMAS.md con: síntoma exacto → hipótesis → causa → solución → por qué así.", size=18, color="#495057")
cats = [
    ("☁ Azure / infraestructura", "azul", ["P-01 budget por CLI", "P-02 cleanup-policy EH", "P-03 SQL sin cupo en 3 regiones", "P-04 keys list sin --rule", "P-05 keyvault no idempotente", "P-06 VM sin cuota de SKU", "P-07 IP de Cloud Shell ≠ mía", "P-08 mail con prefijo live.com#"]),
    ("🧱 Databricks / Unity Catalog", "naranja", ["P-10 CLI sin sudo", "P-11 scope: arg + --json", "P-13 params vs base_parameters", "P-14 catálogo sin storage root", "P-17 numInputRows None", "P-18 contador foreachBatch = 0"]),
    ("🌀 Airflow 3", "celeste", ["P-20 logs sin permiso (uid 50000)", "P-22 JWT distinto por contenedor", "P-23 contraseña que cambia", "P-24 'ds' no existe en manual", "P-25 conexión con token vacío", "P-26 dbt rc=2 sin mensaje"]),
    ("📊 Datos / negocio", "verde", ["P-15 SQL pausada (40613)", "P-16 inserts fila por fila", "P-19 faltaban maestros/reseñas", "P-27 prod sin streaming (freshness!)", "P-28 zonas horarias mezcladas", "P-30 proveedor manda 'pvp'"]),
    ("🪞 Errores míos / de la IA", "violeta", ["P-09 .env sin comillas", "P-12 grep sobre JSON", "P-21 agente IA diagnosticó mal", "P-29 runbook con variable vacía", "P-30 'and' devolvía True (generador)"]),
]
x = 40
for titulo, color, items in cats:
    h = 70 + len(items) * 52
    s.frame_rect(x, 110, 360, max(h, 520), titulo, color, size=20)
    for i, it in enumerate(items):
        s.box(x + 15, 160 + i * 52, 330, 42, it, color, size=16)
    x += 380
s.box(40, 660, 1860, 90, "Patrón: 2 de cada 3 fallas fueron de ENTORNO (permisos, variables, secretos, cuotas, zonas horarias), no de lógica.\nPor eso cada script valida sus entradas al principio (${VAR:?}) y cada error se reproduce a mano con el mismo usuario antes de 'arreglar'.", "amarillo", size=19)
s.save("out/d3_problemas.excalidraw")
