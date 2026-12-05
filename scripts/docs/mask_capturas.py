"""Copia capturas a docs/img tapando datos personales (mail, ID de suscripción).

Las cajas son relativas (0-1) al tamaño de la imagen, así sirven para capturas a distintas escalas.
Uso: python scripts/docs/mask_capturas.py origen.jpg destino.png portal [extra ...]
  perfiles: portal (mail arriba a la derecha), databricks (avatar), ninguno
  extra: x0,y0,x1,y1 en relativo, p. ej. 0.71,0.59,0.985,0.62
"""
import sys

from PIL import Image, ImageDraw, ImageFilter

PERFILES = {
    "portal": [(0.855, 0.0, 1.0, 0.045)],      # mail + directorio del usuario en la barra superior
    "databricks": [(0.975, 0.0, 1.0, 0.05)],   # avatar con iniciales
    "ninguno": [],
}


def tapar(img, caja):
    w, h = img.size
    x0, y0, x1, y1 = int(caja[0] * w), int(caja[1] * h), int(caja[2] * w), int(caja[3] * h)
    zona = img.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(12))
    img.paste(zona, (x0, y0))
    ImageDraw.Draw(img).rectangle((x0, y0, x1, y1), outline=(90, 90, 90))


def main():
    src, dst, perfil, *extra = sys.argv[1:]
    img = Image.open(src).convert("RGB")
    for c in PERFILES[perfil] + [tuple(map(float, e.split(","))) for e in extra]:
        tapar(img, c)
    img.save(dst, optimize=True)


if __name__ == "__main__":
    main()
