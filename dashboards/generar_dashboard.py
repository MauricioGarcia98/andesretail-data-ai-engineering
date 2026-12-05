"""Genera el JSON del dashboard AI/BI "AndesRetail · Ventas y quiebres" (gold de prod).

Por qué un generador y no armarlo a mano en la UI: el JSON queda versionado y se despliega igual en dev y
prod (cambia solo el catálogo con --dataset-catalog). Las queries usan nombres de tabla SIN catálogo.
Uso: python dashboards/generar_dashboard.py > dashboards/ventas_y_quiebres.lakeview.json
"""
import json

ARS = {"type": "number-currency", "currencyCode": "ARS", "abbreviation": "compact",
       "decimalPlaces": {"type": "max", "places": 1}}
PCT = {"type": "number-percent", "decimalPlaces": {"type": "max", "places": 1}}

datasets = [
    {"name": "ds_ventas", "displayName": "Ventas por tienda, canal y categoría",
     "queryLines": [
         "SELECT a.sale_date, a.store_id, coalesce(s.nombre, 'Online') AS tienda, ",
         "coalesce(s.provincia, 'Online') AS provincia, a.channel AS canal, a.categoria, ",
         "a.tickets, a.venta_neta, a.margen, a.devoluciones ",
         "FROM agg_daily_sales a LEFT JOIN dim_store s ON s.store_id = a.store_id"],
     "columns": [
         {"displayName": "Venta neta", "description": "Ventas menos devoluciones (definición acordada con Finanzas)",
          "expression": "SUM(`venta_neta`)"},
         {"displayName": "Margen %", "description": "Margen bruto sobre venta neta",
          "expression": "SUM(`margen`) / SUM(`venta_neta`)"},
         {"displayName": "Tickets", "description": "Comprobantes distintos", "expression": "SUM(`tickets`)"},
         {"displayName": "Ticket promedio", "description": "Venta neta / tickets",
          "expression": "SUM(`venta_neta`) / SUM(`tickets`)"}]},
    {"name": "ds_horas", "displayName": "Ventas por hora",
     "queryLines": [
         "SELECT date_trunc('HOUR', f.sold_at) AS hora, f.channel AS canal, ",
         "coalesce(s.provincia, 'Online') AS provincia, f.net_amount ",
         "FROM fct_sales f LEFT JOIN dim_store s ON s.store_id = f.store_id"]},
    {"name": "ds_stock", "displayName": "Quiebres de stock (última foto del WMS)",
     "queryLines": [
         "SELECT st.fecha, s.nombre AS tienda, s.provincia, st.sku, st.descripcion, st.stock_unidades, ",
         "st.stock_minimo, st.unidades_dia, st.venta_diaria_en_riesgo ",
         "FROM stock_alerts st LEFT JOIN dim_store s ON s.store_id = st.store_id ",
         "ORDER BY st.venta_diaria_en_riesgo DESC"]},
]


def q(ds, fields, disagg=False, name="main_query", orders=None):
    query = {"datasetName": ds, "fields": [{"name": n, "expression": e} for n, e in fields], "disaggregated": disagg}
    if orders:
        query["orders"] = orders
    return [{"name": name, "query": query}]


def text(name, lines, x, y, w, h):
    return {"widget": {"name": name, "multilineTextboxSpec": {"lines": lines}}, "position": {"x": x, "y": y, "width": w, "height": h}}


def counter(name, ds, field, expr, title, fmt, x, y, w=3, h=3):
    return {"widget": {"name": name, "queries": q(ds, [(field, expr)]),
                       "spec": {"version": 2, "widgetType": "counter",
                                "encodings": {"value": {"fieldName": field, "displayName": title, "format": fmt}},
                                "frame": {"title": title, "showTitle": True}}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


V = ("measure(Venta neta)", "MEASURE(`Venta neta`)")
M = ("measure(Margen %)", "MEASURE(`Margen %`)")
layout = [
    text("titulo", ["# AndesRetail · Ventas y quiebres de stock\n",
                    "Datos de **producción** (`gold`), construidos por el pipeline Event Hubs → Databricks → dbt y orquestados con Airflow. ",
                    "Venta neta = ventas − devoluciones. ¿Una pregunta que no está acá? Usá **Ask Genie** (arriba a la derecha)."], 0, 0, 12, 2),
    counter("kpi_venta", "ds_ventas", *V, "Venta neta", ARS, 0, 2),
    counter("kpi_margen", "ds_ventas", *M, "Margen %", PCT, 3, 2),
    counter("kpi_tickets", "ds_ventas", "measure(Tickets)", "MEASURE(`Tickets`)", "Tickets",
            {"type": "number", "abbreviation": "compact", "decimalPlaces": {"type": "max", "places": 1}}, 6, 2),
    counter("kpi_riesgo", "ds_stock", "sum(venta_diaria_en_riesgo)", "SUM(`venta_diaria_en_riesgo`)",
            "Venta diaria en riesgo por quiebres", ARS, 9, 2),
    {"widget": {"name": "bar_categoria", "queries": q("ds_ventas", [("categoria", "`categoria`"), ("canal", "`canal`"), V]),
                "spec": {"version": 3, "widgetType": "bar",
                         "encodings": {"x": {"scale": {"type": "quantitative"}, "fields": [{"fieldName": V[0], "displayName": "Venta neta"}], "format": ARS},
                                       "y": {"fieldName": "categoria", "scale": {"type": "categorical", "sort": {"by": "value"}}, "displayName": "Categoría"},
                                       "color": {"fieldName": "canal", "scale": {"type": "categorical",
                                                 "mappings": [{"value": "tienda", "color": "#1D425C"}, {"value": "online", "color": "#FFA600"}]}, "displayName": "Canal"}},
                         "frame": {"title": "Venta neta por categoría y canal", "showTitle": True}}},
     "position": {"x": 0, "y": 5, "width": 6, "height": 6}},
    {"widget": {"name": "bar_margen", "queries": q("ds_ventas", [("categoria", "`categoria`"), M]),
                "spec": {"version": 3, "widgetType": "bar",
                         "encodings": {"x": {"fieldName": "categoria", "scale": {"type": "categorical", "sort": {"by": "value"}}, "displayName": "Categoría"},
                                       "y": {"fieldName": M[0], "scale": {"type": "quantitative"}, "displayName": "Margen %", "format": PCT}},
                         "frame": {"title": "Margen % por categoría (¿dónde se gana plata?)", "showTitle": True}}},
     "position": {"x": 6, "y": 5, "width": 6, "height": 6}},
    {"widget": {"name": "line_horas", "queries": q("ds_horas", [("hourly(hora)", "DATE_TRUNC(\"HOUR\", `hora`)"), ("canal", "`canal`"), ("sum(net_amount)", "SUM(`net_amount`)")]),
                "spec": {"version": 3, "widgetType": "line",
                         "encodings": {"x": {"fieldName": "hourly(hora)", "scale": {"type": "temporal"}, "displayName": "Hora"},
                                       "y": {"fieldName": "sum(net_amount)", "scale": {"type": "quantitative"}, "displayName": "Venta neta", "format": ARS},
                                       "color": {"fieldName": "canal", "scale": {"type": "categorical",
                                                 "mappings": [{"value": "tienda", "color": "#1D425C"}, {"value": "online", "color": "#FFA600"}]}, "displayName": "Canal"}},
                         "frame": {"title": "Venta por hora (tienda vs. online)", "showTitle": True}}},
     "position": {"x": 0, "y": 11, "width": 8, "height": 6}},
    {"widget": {"name": "pie_canal", "queries": q("ds_ventas", [("canal", "`canal`"), V]),
                "spec": {"version": 3, "widgetType": "pie",
                         "encodings": {"angle": {"fieldName": V[0], "scale": {"type": "quantitative"}, "displayName": "Venta neta", "format": ARS},
                                       "color": {"fieldName": "canal", "scale": {"type": "categorical",
                                                 "mappings": [{"value": "tienda", "color": "#1D425C"}, {"value": "online", "color": "#FFA600"}]}, "displayName": "Canal"}},
                         "frame": {"title": "Mix por canal", "showTitle": True}}},
     "position": {"x": 8, "y": 11, "width": 4, "height": 6}},
    {"widget": {"name": "bar_provincia", "queries": q("ds_ventas", [("provincia", "`provincia`"), V]),
                "spec": {"version": 3, "widgetType": "bar",
                         "encodings": {"x": {"scale": {"type": "quantitative"}, "fields": [{"fieldName": V[0], "displayName": "Venta neta"}], "format": ARS},
                                       "y": {"fieldName": "provincia", "scale": {"type": "categorical", "sort": {"by": "value"}}, "displayName": "Provincia"}},
                         "frame": {"title": "Venta neta por provincia", "showTitle": True}}},
     "position": {"x": 0, "y": 17, "width": 5, "height": 8}},
    {"widget": {"name": "tabla_quiebres", "queries": q("ds_stock", [(c, f"`{c}`") for c in ["tienda", "provincia", "descripcion", "stock_unidades", "stock_minimo", "unidades_dia", "venta_diaria_en_riesgo"]], disagg=True),
                "spec": {"version": 2, "widgetType": "table",
                         "encodings": {"columns": [
                             {"fieldName": "tienda", "displayName": "Tienda"}, {"fieldName": "provincia", "displayName": "Provincia"},
                             {"fieldName": "descripcion", "displayName": "Producto"},
                             {"fieldName": "stock_unidades", "displayName": "Stock"}, {"fieldName": "stock_minimo", "displayName": "Mínimo"},
                             {"fieldName": "unidades_dia", "displayName": "Vende/día"},
                             {"fieldName": "venta_diaria_en_riesgo", "displayName": "Venta en riesgo/día", "format": ARS}]},
                         "frame": {"title": "Quiebres de stock: qué reponer primero (ordenado por plata en riesgo)", "showTitle": True}}},
     "position": {"x": 5, "y": 17, "width": 7, "height": 8}},
]


def filtro(name, field, title, datasets_):
    queries = [{"name": f"{ds}_{field}", "query": {"datasetName": ds, "fields": [{"name": field, "expression": f"`{field}`"}], "disaggregated": False}} for ds in datasets_]
    return {"widget": {"name": name, "queries": queries,
                       "spec": {"version": 2, "widgetType": "filter-multi-select",
                                "encodings": {"fields": [{"fieldName": field, "displayName": title, "queryName": qq["name"]} for qq in queries]},
                                "frame": {"showTitle": True, "title": title}}}}


filtros = [
    {**filtro("f_canal", "canal", "Canal", ["ds_ventas", "ds_horas"]), "position": {"x": 0, "y": 0, "width": 2, "height": 2}},
    {**filtro("f_provincia", "provincia", "Provincia", ["ds_ventas", "ds_horas", "ds_stock"]), "position": {"x": 0, "y": 2, "width": 2, "height": 2}},
]

dashboard = {
    "datasets": datasets,
    "pages": [
        {"name": "resumen", "displayName": "Resumen", "pageType": "PAGE_TYPE_CANVAS", "layoutVersion": "GRID_V1", "layout": layout},
        {"name": "filtros", "displayName": "Filtros", "pageType": "PAGE_TYPE_GLOBAL_FILTERS", "layoutVersion": "GRID_V1", "layout": filtros},
    ],
    "uiSettings": {"theme": {
        "canvasBackgroundColor": {"light": "#F7F8FA", "dark": "#1F272D"},
        "widgetBackgroundColor": {"light": "#FFFFFF", "dark": "#11171C"},
        "widgetBorderColor": {"light": "#FFFFFF", "dark": "#11171C"},
        "fontColor": {"light": "#11171C", "dark": "#E8ECF0"},
        "selectionColor": {"light": "#2272B4", "dark": "#8ACAFF"},
        "visualizationColors": ["#1D425C", "#FFA600", "#DE5582", "#4E5185", "#FF7054", "#995495", "#99DDB4"],
        "widgetHeaderAlignment": "LEFT", "widgetCornerRadius": 10}},
}
print(json.dumps(dashboard, ensure_ascii=False, indent=1))
