"""Datos maestros de AndesRetail: tiendas, productos, proveedores y clientes.

Por qué existe este módulo:
    En una empresa real los datos maestros (qué tiendas hay, qué se vende) cambian poco y
    todos los demás datos (ventas, pedidos, stock) los referencian. Si los generamos al azar
    en cada evento, las ventas no podrían unirse con el catálogo y el laboratorio no tendría
    sentido. Por eso se generan UNA vez, con semilla fija (reproducibles), y el resto del
    generador los reutiliza.
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass
from datetime import date, timedelta

from faker import Faker

SEED = 42  # misma semilla = mismos datos maestros en tu Codespace, en CI y en mi entorno

PROVINCIAS_CIUDADES = [
    ("Buenos Aires", "La Plata"), ("Buenos Aires", "Mar del Plata"), ("Buenos Aires", "Virrey del Pino"),
    ("CABA", "Palermo"), ("CABA", "Caballito"), ("CABA", "Belgrano"), ("Córdoba", "Córdoba"),
    ("Santa Fe", "Rosario"), ("Mendoza", "Mendoza"), ("Tucumán", "San Miguel de Tucumán"),
    ("Neuquén", "Neuquén"), ("Salta", "Salta"),
]

CATEGORIAS = {
    # categoría: (rango de precio ARS, margen típico, proveedores)
    "Almacén": ((800, 6000), 0.28, ["PRV01", "PRV02"]),
    "Bebidas": ((900, 9000), 0.30, ["PRV03"]),
    "Lácteos": ((700, 5000), 0.22, ["PRV04"]),
    "Limpieza": ((1200, 12000), 0.35, ["PRV05"]),
    "Perfumería": ((1500, 18000), 0.40, ["PRV05", "PRV06"]),
    "Frescos": ((1500, 15000), 0.25, ["PRV07"]),
}

PROVEEDORES = {
    "PRV01": "Molinos del Sur SA", "PRV02": "Alimentos Pampeanos SRL", "PRV03": "Bebidas Andinas SA",
    "PRV04": "Lácteos La Cuenca", "PRV05": "Higiene Total SA", "PRV06": "Cosmética Patagonia",
    "PRV07": "Frigorífico y Huerta Unidos",
}

MARCAS = ["Andes Selección", "Del Valle", "Pampa", "Austral", "Cumbre", "Litoral", "Norteña", "Cuyo"]
PRODUCTOS_BASE = {
    "Almacén": ["Arroz largo fino 1kg", "Fideos tirabuzón 500g", "Aceite girasol 1.5L", "Yerba mate 1kg",
                "Azúcar 1kg", "Harina 000 1kg", "Lentejas 400g", "Tomate triturado 520g"],
    "Bebidas": ["Gaseosa cola 2.25L", "Agua mineral 2L", "Cerveza lata 473ml", "Vino Malbec 750ml",
                "Jugo naranja 1L", "Fernet 750ml"],
    "Lácteos": ["Leche entera 1L", "Yogur bebible 1L", "Queso cremoso kg", "Manteca 200g", "Dulce de leche 400g"],
    "Limpieza": ["Lavandina 2L", "Detergente 750ml", "Jabón en polvo 3kg", "Papel higiénico x4"],
    "Perfumería": ["Shampoo 400ml", "Desodorante aerosol", "Pasta dental 90g", "Jabón tocador x3"],
    "Frescos": ["Asado kg", "Pollo entero kg", "Tomate kg", "Papa kg", "Banana kg", "Manzana kg"],
}


@dataclass
class Store:
    store_id: str
    nombre: str
    provincia: str
    ciudad: str
    formato: str          # hiper / super / express: cambia el volumen de ventas
    apertura: str
    peso_ventas: float     # cuánto vende relativo a las demás


@dataclass
class Product:
    sku: str
    descripcion: str
    categoria: str
    marca: str
    proveedor_id: str
    precio_lista: float
    costo: float


@dataclass
class Customer:
    customer_id: str
    nombre: str
    email: str
    provincia: str
    fecha_alta: str
    segmento: str          # club_oro / club / ocasional


def build_stores(n: int = 40) -> list[Store]:
    rnd = random.Random(SEED)
    stores = []
    for i in range(1, n + 1):
        prov, ciudad = rnd.choice(PROVINCIAS_CIUDADES)
        formato = rnd.choices(["hiper", "super", "express"], weights=[2, 5, 3])[0]
        peso = {"hiper": 3.0, "super": 1.5, "express": 0.6}[formato] * rnd.uniform(0.8, 1.2)
        stores.append(Store(f"T{i:03d}", f"Andes {formato.title()} {ciudad}", prov, ciudad, formato,
                            str(date(2015, 1, 1) + timedelta(days=rnd.randint(0, 3000))), round(peso, 3)))
    return stores


def build_products() -> list[Product]:
    rnd = random.Random(SEED)
    products, n = [], 1
    for cat, ((pmin, pmax), margen, provs) in CATEGORIAS.items():
        for base in PRODUCTOS_BASE[cat]:
            for marca in rnd.sample(MARCAS, k=rnd.randint(3, 6)):
                precio = round(rnd.uniform(pmin, pmax), -1)
                products.append(Product(f"SKU{n:05d}", f"{base} {marca}", cat, marca, rnd.choice(provs),
                                        precio, round(precio * (1 - margen * rnd.uniform(0.8, 1.2)), 2)))
                n += 1
    return products


def build_customers(n: int = 20_000) -> list[Customer]:
    fake = Faker("es_AR")
    Faker.seed(SEED)
    rnd = random.Random(SEED)
    out = []
    for i in range(1, n + 1):
        prov, _ = rnd.choice(PROVINCIAS_CIUDADES)
        nombre = fake.name()
        usuario = nombre.lower().replace(" ", ".").replace("á", "a").replace("é", "e").replace("í", "i") \
            .replace("ó", "o").replace("ú", "u").replace("ñ", "n")
        out.append(Customer(f"C{i:06d}", nombre, f"{usuario}{i}@{rnd.choice(['gmail.com', 'hotmail.com', 'yahoo.com.ar'])}",
                            prov, str(date(2019, 1, 1) + timedelta(days=rnd.randint(0, 2400))),
                            rnd.choices(["club_oro", "club", "ocasional"], weights=[1, 4, 5])[0]))
    return out


def as_dicts(items) -> list[dict]:
    return [asdict(x) for x in items]
