from xb import Scene
s = Scene()
s.text(40, 10, "AndesRetail · Del dato crudo a la decisión (arquitectura medallion)", size=34)
s.text(40, 60, "Cada capa tiene UNA promesa. Si una capa rompe su promesa, el pipeline se frena antes de que llegue a Dirección.", size=18, color="#495057")

# Fuentes
s.frame_rect(30, 110, 300, 600, "1 · FUENTES", "gris")
pos = s.box(55, 160, 250, 95, "🛒 Cajas POS · 40 tiendas\nventas en vivo → Kafka\n(Event Hubs)", "naranja", size=16)
sql = s.box(55, 285, 250, 95, "🌐 E-commerce\nAzure SQL · pedidos\n(hora LOCAL ⚠ P-28)", "naranja", size=16)
prv = s.box(55, 410, 250, 95, "📄 7 proveedores\nCSV de precios diarios\n(cambian columnas ⚠ INC-01)", "naranja", size=16)
wms = s.box(55, 535, 250, 95, "📦 WMS\nfoto de stock nocturna\n(JSON)", "naranja", size=16)

# Bronze
s.frame_rect(380, 110, 330, 600, "2 · BRONZE", "bronce")
b1 = s.box(405, 175, 280, 130, "pos_events_raw\nStructured Streaming\navailableNow cada 15 min\n+ checkpoint (offset)", "bronce", size=16)
b2 = s.box(405, 335, 280, 130, "ecom_*_raw\nJDBC incremental\nupdated_at > watermark − 10′", "bronce", size=16)
b3 = s.box(405, 495, 280, 130, "supplier_prices_raw\nwms_stock_raw\nAuto Loader · rescue mode\n→ _rescued_data", "bronce", size=16)
s.text(400, 650, "Promesa: no se pierde NADA,\nni lo que no entendemos.", size=17, color="#8a5a2b")

# Silver
s.frame_rect(760, 110, 330, 600, "3 · SILVER", "plata")
s1 = s.box(785, 175, 280, 130, "pos_sales_lines\ndedup por event_id\ndropDuplicates\nWithinWatermark", "plata", size=16)
s2 = s.box(785, 335, 280, 130, "orders · customers\nMERGE idempotente\ntimestamps → UTC", "plata", size=16)
s3 = s.box(785, 495, 280, 130, "supplier_prices\n+ cuarentena\n(precio_nulo, costo > precio)", "plata", size=16)
s.text(780, 650, "Promesa: 1 fila = 1 hecho real,\ntipos y zonas horarias correctos.", size=17, color="#495057")

# Gold
s.frame_rect(1140, 110, 330, 600, "4 · GOLD", "oro")
g1 = s.box(1165, 175, 280, 110, "dbt · star schema\nfct_sales · dim_product\ndim_store · dim_date", "oro", size=16)
g2 = s.box(1165, 315, 280, 110, "SCD2 (snapshot)\nhistoria de precios", "oro", size=16)
g3 = s.box(1165, 455, 280, 110, "IA en SQL\nai_analyze_sentiment\nai_classify (reseñas)", "oro", size=16)
s.text(1160, 600, "Promesa: una sola definición\nde 'venta' y de 'margen'.\n28 tests dbt lo vigilan.", size=17, color="#e67700")

# Consumidores
s.frame_rect(1520, 110, 290, 600, "5 · QUIÉN LO USA", "verde")
c1 = s.box(1545, 175, 240, 110, "📊 Dashboard + Genie\nComercial / Dirección", "verde")
c2 = s.box(1545, 330, 240, 110, "🤖 Agente de operaciones\n(lee ops.job_runs)", "violeta")
c3 = s.box(1545, 485, 240, 110, "🔔 Alertas\nAirflow callbacks", "rojo")

for a, b in [(pos, b1), (sql, b2), (prv, b3), (wms, b3), (b1, s1), (b2, s2), (b3, s3), (s1, g1), (s2, g1), (s3, g2), (s2, g3), (g1, c1), (g3, c1)]:
    s.arrow(a, b)
s.arrow(s3, c3, "cuarentena > 0\n→ job en rojo", color="#e03131", dashed=True, side=("b", "b"), bend=110)

# guardianes
q = s.box(380, 770, 1090, 80, "🛡  dbt source freshness ANTES de dbt build: si silver no se actualizó en 2 h, NO se construye gold\n(así se detectó P-27 y P-28 en prod)", "rojo", size=18)
s.save("out/d1_medallion.excalidraw")
