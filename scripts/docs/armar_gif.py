"""Arma un GIF narrado a partir de capturas YA enmascaradas (docs/img), con una franja de texto por paso.

Por qué no usar directamente los GIFs grabados del navegador: esos muestran el mail de la cuenta en la
barra del portal. Estos salen de capturas que pasaron por mask_capturas.py → se pueden publicar.
Uso: python scripts/docs/armar_gif.py salida.gif "img1.png|Texto paso 1" "img2.png|Texto paso 2" ...
"""
import sys

from PIL import Image, ImageDraw, ImageFont

ANCHO, FRANJA = 1200, 64
FUENTE = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)


def cuadro(path, texto, n, total):
    texto = "".join(c for c in texto if ord(c) < 0x2600 or c in "✓✗").replace("  ", " ").strip()  # DejaVu no tiene emojis
    img = Image.open(path).convert("RGB")
    img = img.resize((ANCHO, int(img.height * ANCHO / img.width)), Image.LANCZOS)
    out = Image.new("RGB", (ANCHO, img.height + FRANJA), (24, 24, 27))
    out.paste(img, (0, 0))
    d = ImageDraw.Draw(out)
    d.rectangle((0, img.height, int(ANCHO * n / total), img.height + 5), fill=(240, 140, 0))  # barra de progreso
    d.text((20, img.height + 18), f"{n}/{total}  {texto}", font=FUENTE, fill=(255, 255, 255))
    return out


def main():
    salida, *pasos = sys.argv[1:]
    frames = [cuadro(p.split("|")[0], p.split("|")[1], i + 1, len(pasos)) for i, p in enumerate(pasos)]
    h = max(f.height for f in frames)
    frames = [f if f.height == h else f.crop((0, 0, ANCHO, h)) for f in frames]
    pal = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT) for f in frames]
    pal[0].save(salida, save_all=True, append_images=pal[1:], duration=2600, loop=0, optimize=True)


if __name__ == "__main__":
    main()
