#!/usr/bin/env python3
"""Renderiza el video Reox Lab ventana-tejado-humo (1080x1920, 30 fps).

Usa los campos reales de OpenFOAM (humo escalar, velocidad, temperatura)
extraidos en HAL. Actos: gancho, escenario, caso A, codigo, contraste
A/B a 15 grados, variante a 7 grados, veredicto con leyenda TEJADO y
tarjeta oficial exacta al final. Todo el texto en espanol, decimales
con punto.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

BASE = os.path.expanduser("~/ventana-tejado-humo-build")
W, H, FPS, DUR = 1080, 1920, 30, 54.0
DORADO = (232, 184, 96)
CREMA = (245, 238, 222)
FONDO = (13, 16, 28)
FUENTE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FUENTE_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FUENTE_M = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
CASOS = ["a15-recto", "b15-arriba", "a7-recto", "b7-arriba"]


def fuente(tam, mono=False, regular=False):
    """Devuelve una fuente DejaVu del tamano pedido."""
    ruta = FUENTE_M if mono else (FUENTE_R if regular else FUENTE)
    return ImageFont.truetype(ruta, tam)


def cargar():
    """Carga campos y mediciones de los cuatro casos."""
    datos = {}
    for caso in CASOS:
        z = np.load(os.path.join(BASE, caso + "-campos.npz"))
        datos[caso] = {k: z[k] for k in z.files}
    with open(os.path.join(BASE, "mediciones.json")) as f:
        mediciones = json.load(f)
    return datos, mediciones


def interp_tiempo(datos, caso, campo, t):
    """Interpola linealmente un campo entre tiempos escritos."""
    tiempos = datos[caso]["tiempos"]
    arr = datos[caso][campo]
    if t <= tiempos[0]:
        return arr[0]
    if t >= tiempos[-1]:
        return arr[-1]
    i = int(np.searchsorted(tiempos, t)) - 1
    f = (t - tiempos[i]) / (tiempos[i + 1] - tiempos[i])
    return arr[i] * (1 - f) + arr[i + 1] * f


def pct_en(mediciones, caso, t):
    """Porcentaje de humo dentro interpolado en el tiempo t."""
    serie = mediciones[caso]
    ts = [s["t"] for s in serie]
    ps = [s["pct_dentro"] for s in serie]
    return float(np.interp(t, ts, ps))


class Panel:
    """Panel de escena: transforma metros a pixeles y dibuja el campo."""

    def __init__(self, x0, y0, ancho, recorte):
        """Guarda posicion, ancho y recorte (xmin,xmax,ymin,ymax) en m."""
        self.x0, self.y0, self.ancho = x0, y0, ancho
        self.xmin, self.xmax, self.ymin, self.ymax = recorte
        self.escala = ancho / (self.xmax - self.xmin)
        self.alto = int((self.ymax - self.ymin) * self.escala)

    def px(self, x, y):
        """Convierte coordenadas del mundo (m) a pixeles del lienzo."""
        return (self.x0 + (x - self.xmin) * self.escala,
                self.y0 + (self.ymax - y) * self.escala)

    def imagen_campo(self, datos, caso, t):
        """Imagen RGB del panel: temperatura de fondo y humo encima."""
        xs, ys = datos[caso]["xs"], datos[caso]["ys"]
        cx, cy = 0.5 * (xs[:-1] + xs[1:]), 0.5 * (ys[:-1] + ys[1:])
        ix = np.where((cx >= self.xmin) & (cx <= self.xmax))[0]
        iy = np.where((cy >= self.ymin) & (cy <= self.ymax))[0]
        humo = interp_tiempo(datos, caso, "humo", t)[np.ix_(iy, ix)]
        temp = interp_tiempo(datos, caso, "temp", t)[np.ix_(iy, ix)]
        solido = np.isnan(humo)
        # Fondo por temperatura: azul frio fuera, ambar calido dentro.
        f = np.clip((temp - 273.15) / 21.0, 0, 1)
        img = np.zeros(humo.shape + (3,), dtype=np.float32)
        frio = np.array([16, 42, 92], dtype=np.float32)
        calido = np.array([92, 52, 30], dtype=np.float32)
        for c in range(3):
            img[:, :, c] = frio[c] * (1 - f) + calido[c] * f
        # Humo: amarillo palido -> naranja -> rojo segun concentracion.
        h = np.clip(np.nan_to_num(humo), 0, 1)
        alfa = np.clip(h * 2.2, 0, 0.96)[..., None]
        color_humo = np.zeros_like(img)
        color_humo[:, :, 0] = 255
        color_humo[:, :, 1] = 235 - 165 * h
        color_humo[:, :, 2] = 170 - 160 * h
        img = img * (1 - alfa) + color_humo * alfa
        img[solido] = (24, 20, 26)
        pil = Image.fromarray(np.flipud(img).astype(np.uint8))
        return pil.resize((self.ancho, self.alto), Image.BILINEAR)


def dibujar_casa(draw, panel, apertura):
    """Dibuja tejado con tejas, muros, suelo, banco y persona sentada."""
    p = panel.px
    # Suelo de madera y nieve exterior.
    draw.rectangle([p(panel.xmin, 0.02), p(0, -0.15)], fill=(210, 225, 240))
    draw.rectangle([p(0, 0.02), p(6, -0.15)], fill=(120, 78, 44))
    for x in np.arange(0.2, 4.6, 0.45):
        draw.line([p(x, 0.02), p(x, -0.15)], fill=(90, 56, 30), width=3)
    # Muros.
    draw.rectangle([p(-0.16, 1.38), p(0, 0)], fill=(70, 58, 66))
    draw.rectangle([p(6, 1.38), p(6.16, 0)], fill=(70, 58, 66))
    # Tejado: banda gruesa con lineas de teja.
    for (ax, ay, bx, by) in ((-0.35, 0.85, 3.0, 4.2), (3.0, 4.2, 6.35, 0.85)):
        draw.line([p(ax, ay), p(bx, by)], fill=(46, 34, 44),
                  width=max(8, int(0.17 * panel.escala)))
        draw.line([p(ax, ay + 0.09), p(bx, by + 0.09)], fill=(96, 62, 58),
                  width=max(4, int(0.05 * panel.escala)))
    for s in np.arange(0.15, 4.6, 0.32):
        x = -0.25 + s * 0.7071
        y = 0.95 + s * 0.7071
        if 1.15 < s < 2.45:
            continue
        draw.line([p(x - 0.06, y + 0.06), p(x + 0.06, y - 0.06)],
                  fill=(130, 84, 76), width=3)
    # Hueco de ventana y hoja basculante con cristal.
    hx = -0.25 + 1.79 * 0.7071
    hy = 0.95 + 1.79 * 0.7071
    ang = math.radians(45 + apertura)
    ax, ay = hx - 0.59 * math.cos(ang), hy - 0.59 * math.sin(ang)
    bx, by = hx + 0.59 * math.cos(ang), hy + 0.59 * math.sin(ang)
    draw.line([p(ax, ay), p(bx, by)], fill=(150, 205, 235),
              width=max(6, int(0.045 * panel.escala)))
    draw.line([p(ax, ay), p(bx, by)], fill=(240, 220, 170), width=3)
    for (ex, ey) in ((ax, ay), (bx, by), (hx, hy)):
        exx, eyy = p(ex, ey)
        r = 7
        draw.ellipse([exx - r, eyy - r, exx + r, eyy + r], fill=DORADO)
    # Banco y persona (silueta detallada, cabeza segun el caso se anota
    # con la flecha del soplo).
    draw.rectangle([p(1.52, 0.52), p(2.10, 0.40)], fill=(140, 96, 58))
    draw.rectangle([p(1.95, 0.42), p(2.05, 0.0)], fill=(110, 72, 42))
    piel, ropa, pantalon = (232, 184, 150), (44, 96, 130), (52, 52, 78)
    draw.line([p(1.72, 1.42), p(1.78, 0.66)], fill=ropa,
              width=int(0.30 * panel.escala))                     # torso
    draw.line([p(1.78, 0.60), p(1.38, 0.58)], fill=pantalon,
              width=int(0.20 * panel.escala))                     # muslo
    draw.line([p(1.38, 0.58), p(1.38, 0.06)], fill=pantalon,
              width=int(0.16 * panel.escala))                     # espinilla
    draw.line([p(1.70, 1.30), p(1.46, 0.78)], fill=ropa,
              width=int(0.13 * panel.escala))                     # brazo
    cxp, cyp = p(1.64, 1.52)
    r = 0.115 * panel.escala
    draw.ellipse([cxp - r, cyp - r, cxp + r, cyp + r], fill=piel)
    draw.arc([cxp - r, cyp - r, cxp + r, cyp + r], 200, 340,
             fill=(40, 30, 26), width=max(4, int(r * 0.35)))     # pelo
    draw.ellipse([p(1.30, 0.10), p(1.52, 0.0)], fill=(30, 28, 34))  # zapato


class Particulas:
    """Trazadoras advectadas con el campo de velocidad real."""

    def __init__(self, n, recorte, semilla):
        """Siembra n particulas al azar dentro del recorte."""
        self.rng = np.random.default_rng(semilla)
        self.recorte = recorte
        self.pos = self.sembrar(n)

    def sembrar(self, n):
        """Posiciones aleatorias, densas cerca de ventana y persona."""
        xmin, xmax, ymin, ymax = self.recorte
        pos = np.column_stack([
            self.rng.uniform(xmin, xmax, n),
            self.rng.uniform(ymin, ymax, n)])
        cerca = np.column_stack([
            self.rng.normal(1.2, 0.9, n // 2),
            self.rng.normal(1.9, 0.9, n // 2)])
        pos[:n // 2] = cerca
        return pos

    def paso(self, datos, caso, t, dt):
        """Avanza las particulas dt segundos de simulacion."""
        xs, ys = datos[caso]["xs"], datos[caso]["ys"]
        cx, cy = 0.5 * (xs[:-1] + xs[1:]), 0.5 * (ys[:-1] + ys[1:])
        u = interp_tiempo(datos, caso, "u", t)
        v = interp_tiempo(datos, caso, "v", t)
        ix = np.clip(np.searchsorted(cx, self.pos[:, 0]) - 1, 0, len(cx) - 1)
        iy = np.clip(np.searchsorted(cy, self.pos[:, 1]) - 1, 0, len(cy) - 1)
        uu, vv = u[iy, ix], v[iy, ix]
        mal = np.isnan(uu) | np.isnan(vv)
        self.pos[:, 0] += np.nan_to_num(uu) * dt
        self.pos[:, 1] += np.nan_to_num(vv) * dt
        xmin, xmax, ymin, ymax = self.recorte
        fuera = mal | (self.pos[:, 0] < xmin) | (self.pos[:, 0] > xmax) \
            | (self.pos[:, 1] < ymin) | (self.pos[:, 1] > ymax)
        if fuera.any():
            self.pos[fuera] = self.sembrar(int(fuera.sum()))

    def dibujar(self, draw, panel):
        """Dibuja las trazadoras como puntos claros."""
        for x, y in self.pos:
            px, py = panel.px(x, y)
            if panel.x0 <= px <= panel.x0 + panel.ancho \
                    and panel.y0 <= py <= panel.y0 + panel.alto:
                draw.ellipse([px - 1, py - 1, px + 2, py + 2],
                             fill=(165, 185, 215))


def texto_centrado(draw, y, texto, fnt, color=CREMA, x=W // 2):
    """Escribe texto centrado en x a la altura y."""
    draw.text((x, y), texto, font=fnt, fill=color, anchor="ma")


def envolver(draw, texto, fnt, ancho_max):
    """Parte un texto en lineas que caben en ancho_max pixeles."""
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = (actual + " " + palabra).strip()
        if draw.textlength(prueba, font=fnt) <= ancho_max:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def cabecera(img, draw, logo):
    """Logo v2 dorado, nombre y credito OpenFOAM en la cabecera."""
    img.paste(logo, (36, 30))
    draw.text((150, 38), "REOX LAB", font=fuente(54), fill=CREMA)
    draw.text((152, 100), "Aire en casa en invierno", font=fuente(30, regular=True),
              fill=(190, 198, 220))
    texto = "Modelado con OpenFOAM"
    fnt = fuente(30)
    ancho = draw.textlength(texto, font=fnt) + 44
    draw.rounded_rectangle([W - ancho - 36, 44, W - 36, 104], 30,
                           outline=DORADO, width=3)
    draw.text((W - ancho / 2 - 36, 58), texto, font=fnt, fill=DORADO,
              anchor="ma")


def medidor(draw, x, y, ancho, pct, etiqueta, color):
    """Barra de porcentaje de humo dentro con su valor."""
    draw.text((x, y), etiqueta, font=fuente(34), fill=CREMA)
    draw.text((x + ancho, y - 6), f"{pct:.0f} %", font=fuente(52),
              fill=color, anchor="ra")
    draw.rounded_rectangle([x, y + 52, x + ancho, y + 84], 16,
                           fill=(40, 46, 66))
    relleno = ancho * min(max(pct, 0), 100) / 100
    if relleno > 32:
        draw.rounded_rectangle([x, y + 52, x + relleno, y + 84], 16,
                               fill=color)


def flecha_soplo(draw, panel, direccion):
    """Flecha del soplo desde la boca en la direccion del caso."""
    ang = math.radians(0 if direccion == "recto" else 70)
    ax, ay = 1.48, 1.52
    bx, by = ax - 0.55 * math.cos(ang), ay + 0.55 * math.sin(ang)
    draw.line([panel.px(ax, ay), panel.px(bx, by)], fill=(255, 220, 120),
              width=9)
    for giro in (150, -150):
        a2 = math.radians(180 - math.degrees(ang) + giro - 180)
        cx = bx + 0.16 * math.cos(math.pi - ang + math.radians(giro) * 0.28)
        cy = by + 0.16 * math.sin(math.pi - ang + math.radians(giro) * 0.28)
        draw.line([panel.px(bx, by), panel.px(cx, cy)],
                  fill=(255, 220, 120), width=8)


def escena(img, draw, datos, caso, t, panel, apertura, particulas=None,
           dt_sim=0.0, malla=False):
    """Compone un panel completo: campo, casa, trazadoras y marco."""
    img.paste(panel.imagen_campo(datos, caso, t), (panel.x0, panel.y0))
    if malla:
        for x in np.arange(-1.5, 4.7, 0.25):
            draw.line([panel.px(x, panel.ymin), panel.px(x, panel.ymax)],
                      fill=(120, 160, 220), width=1)
        for y in np.arange(0, 5.0, 0.25):
            draw.line([panel.px(panel.xmin, y), panel.px(panel.xmax, y)],
                      fill=(120, 160, 220), width=1)
    dibujar_casa(draw, panel, apertura)
    if particulas is not None:
        particulas.paso(datos, caso, t, dt_sim)
        particulas.dibujar(draw, panel)
    draw.rounded_rectangle(
        [panel.x0, panel.y0, panel.x0 + panel.ancho, panel.y0 + panel.alto],
        24, outline=(90, 104, 140), width=4)


def fondo():
    """Lienzo con degradado vertical azul noche."""
    grad = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array([10, 13, 26]) * (1 - grad)
           + np.array([24, 20, 38]) * grad).astype(np.uint8)
    return Image.fromarray(np.repeat(arr, W, axis=1))


def cargar_logo():
    """Recorta el logo v2 dorado y lo deja listo para la cabecera."""
    logo = Image.open(os.path.join(BASE, "logo-v2.png")).convert("RGB")
    logo = ImageEnhance.Brightness(logo.crop((330, 280, 1300, 1330))).enhance(1.5).resize((96, 104))
    mascara = Image.new("L", logo.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle(
        [0, 0, logo.size[0], logo.size[1]], 18, fill=255)
    salida = Image.new("RGB", logo.size, FONDO)
    salida.paste(logo, (0, 0), mascara)
    return salida


def acto_de(t):
    """Devuelve el nombre del acto para el tiempo de video t."""
    for limite, nombre in ((4, "gancho"), (10, "escenario"), (20, "casoA"),
                           (24, "codigo"), (38, "contraste"),
                           (45, "siete"), (51, "veredicto")):
        if t < limite:
            return nombre
    return "tarjeta"


def fotograma(t, datos, mediciones, logo, tarjeta, estado):
    """Construye el fotograma del tiempo de video t."""
    acto = acto_de(t)
    if acto == "tarjeta":
        return tarjeta.copy()
    img = fondo()
    draw = ImageDraw.Draw(img)
    cabecera(img, draw, logo)
    recorte = (-1.7, 4.7, -0.15, 5.0)
    recorte2 = (-1.5, 3.9, -0.1, 4.35)
    if estado.get("acto") != acto:
        estado.clear()
        estado["acto"] = acto
        estado["part"] = {}
    def particulas(clave, rec):
        """Trazadoras persistentes por panel dentro del acto."""
        if clave not in estado["part"]:
            estado["part"][clave] = Particulas(380, rec, hash(clave) % 9999)
        return estado["part"][clave]

    if acto == "gancho":
        tsim = 12 + (t / 4) * 8
        panel = Panel(30, 300, 1020, recorte)
        escena(img, draw, datos, "b15-arriba", tsim, panel, 15,
               particulas("g", recorte), 8 / 4 / FPS)
        flecha_soplo(draw, panel, "arriba")
        texto_centrado(draw, 150, "¿Por dónde sale antes el humo?",
                       fuente(56))
        texto_centrado(draw, 222, "¿Recto o hacia arriba?", fuente(44),
                       DORADO)
        texto_centrado(draw, 1210, "Ventana de tejado abierta 15°",
                       fuente(46))
        for i, linea in enumerate(envolver(
                draw, "En invierno el aire frío entra por abajo y el "
                "caliente sale por arriba. El humo lo nota.",
                fuente(38, regular=True), 940)):
            texto_centrado(draw, 1300 + i * 52, linea,
                           fuente(38, regular=True), (205, 212, 232))
        medidor(draw, 70, 1520, 940,
                pct_en(mediciones, "b15-arriba", tsim),
                "Humo que queda dentro", (120, 220, 160))
        texto_centrado(draw, 1700, f"Reloj de simulación: {tsim:.0f} s",
                       fuente(34, regular=True), (170, 180, 205))
    elif acto == "escenario":
        tsim = (t - 4) / 6 * 6
        panel = Panel(30, 300, 1020, recorte)
        escena(img, draw, datos, "a15-recto", tsim, panel, 15,
               particulas("e", recorte), 1 / FPS)
        texto_centrado(draw, 150, "El ático y la ventana", fuente(56))
        texto_centrado(draw, 222, "Tejado 45° · hoja de 1.18 m",
                       fuente(40), DORADO)
        # Etiquetas de medidas sobre la escena.
        for (x, y, txt) in ((-1.55, 3.6, "0 °C fuera"), (2.9, 0.35, "21 °C dentro"),
                            (0.30, 2.62, "bisagra"), (1.95, 2.15, "15°")):
            px, py = panel.px(x, y)
            draw.rounded_rectangle([px - 8, py - 6, px + draw.textlength(
                txt, font=fuente(34)) + 16, py + 44], 12, fill=(10, 14, 26))
            draw.text((px, py), txt, font=fuente(34), fill=CREMA)
        datos_txt = ["Sin viento. Puerta cerrada: la ventana es la",
                     "única abertura. Tres bocanadas, una cada 12 s,",
                     "a 2.0 m/s. Solo cambia la dirección del soplo."]
        for i, linea in enumerate(datos_txt):
            texto_centrado(draw, 1250 + i * 56, linea, fuente(40),
                           (220, 226, 242))
        texto_centrado(draw, 1480, "A  recto, por debajo de la hoja",
                       fuente(44), (255, 170, 110))
        texto_centrado(draw, 1560, "B  hacia arriba, sobre la bisagra",
                       fuente(44), (120, 220, 160))
        texto_centrado(draw, 1700, "El humo es un marcador pasivo",
                       fuente(34, regular=True), (170, 180, 205))
    elif acto == "casoA":
        tsim = 3 + (t - 10) / 10 * 30
        panel = Panel(30, 300, 1020, recorte)
        escena(img, draw, datos, "a15-recto", tsim, panel, 15,
               particulas("a", recorte), 3 / FPS)
        flecha_soplo(draw, panel, "recto")
        texto_centrado(draw, 150, "Caso A: sopla recto", fuente(58))
        texto_centrado(draw, 222, "Sale bajo la hoja… y parte vuelve",
                       fuente(40), (255, 170, 110))
        medidor(draw, 70, 1240, 940, pct_en(mediciones, "a15-recto", tsim),
                "Humo que queda dentro (A)", (255, 150, 90))
        texto_centrado(draw, 1420, f"a {tsim:.0f} s de simulación",
                       fuente(38, regular=True), (200, 208, 228))
        for i, linea in enumerate(envolver(
                draw, "La boca queda bajo la bisagra: el chorro choca con "
                "la corriente fría entrante y el humo cae al suelo.",
                fuente(38, regular=True), 940)):
            texto_centrado(draw, 1520 + i * 52, linea,
                           fuente(38, regular=True), (205, 212, 232))
    elif acto == "codigo":
        tsim = 15 + (t - 20) / 4 * 8
        panel = Panel(30, 300, 1020, recorte)
        escena(img, draw, datos, "b15-arriba", tsim, panel, 15,
               particulas("c", recorte), 2 / FPS, malla=True)
        texto_centrado(draw, 150, "Así se modeló", fuente(58))
        texto_centrado(draw, 222, "43 934 celdas a 15° · 58 711 a 7°",
                       fuente(40), DORADO)
        codigo = ["solver          fluid;   // OpenFOAM 14",
                  "model           kEpsilon;",
                  "boca  uniformFixedValue  // 2.0 m/s",
                  "humo  scalarTransport     // pasivo",
                  "T dentro 294.15 K · fuera 273.15 K"]
        draw.rounded_rectangle([50, 1240, 1030, 1560], 24,
                               fill=(8, 12, 24), outline=DORADO, width=3)
        for i, linea in enumerate(codigo):
            draw.text((86, 1280 + i * 56), linea, font=fuente(33, mono=True),
                      fill=(190, 235, 200))
        texto_centrado(draw, 1620, "Casos realmente simulados, misma escala",
                       fuente(38), (220, 226, 242))
        texto_centrado(draw, 1700, "El código completo va en GitHub",
                       fuente(34, regular=True), (170, 180, 205))
    elif acto in ("contraste", "siete"):
        if acto == "contraste":
            tsim = 3 + (t - 24) / 14 * 42
            casos, apertura = ("a15-recto", "b15-arriba"), 15
            titulo, sub = "A recto contra B arriba", "Misma escala · 15°"
        else:
            tsim = 20 + (t - 38) / 7 * 21
            casos, apertura = ("a7-recto", "b7-arriba"), 7
            titulo, sub = "¿Y entreabierta, a 7°?", "La rendija manda"
        texto_centrado(draw, 150, titulo, fuente(54))
        texto_centrado(draw, 222, sub, fuente(40), DORADO)
        for i, (caso, etiqueta, color) in enumerate((
                (casos[0], "A recto", (255, 150, 90)),
                (casos[1], "B hacia arriba", (120, 220, 160)))):
            y0 = 285 + i * 764
            panel = Panel(140, y0, 800, recorte2)
            escena(img, draw, datos, caso, tsim, panel, apertura,
                   particulas(caso, recorte2), 3 / FPS)
            flecha_soplo(draw, panel, "recto" if i == 0 else "arriba")
            draw.rounded_rectangle([86, y0 + 14, 86 + draw.textlength(
                etiqueta, font=fuente(38)) + 36, y0 + 74], 16,
                fill=(10, 14, 26))
            draw.text((104, y0 + 24), etiqueta, font=fuente(38), fill=color)
            medidor(draw, 140, y0 + panel.alto + 14, 800,
                    pct_en(mediciones, caso, tsim),
                    "Queda dentro", color)
        texto_centrado(draw, 1845, f"a {tsim:.0f} s de simulación",
                       fuente(36, regular=True), (190, 198, 220))
    elif acto == "veredicto":
        tsim = 29 + (t - 45) / 6 * 12
        panel = Panel(30, 290, 1020, recorte)
        escena(img, draw, datos, "b15-arriba", tsim, panel, 15,
               particulas("v", recorte), 2 / FPS)
        flecha_soplo(draw, panel, "arriba")
        texto_centrado(draw, 150, "Arriba gana pronto", fuente(60),
                       (120, 220, 160))
        texto_centrado(draw, 222, "Recto remonta al final: mira el instante",
                       fuente(40), CREMA)
        # Tabla de lecturas etiquetadas por instante.
        draw.rounded_rectangle([60, 1190, 1020, 1520], 24,
                               fill=(10, 15, 30), outline=(90, 104, 140),
                               width=3)
        draw.text((110, 1225), "Humo que queda dentro", font=fuente(38),
                  fill=CREMA)
        draw.text((970, 1225), "A recto   B arriba", font=fuente(34),
                  fill=(190, 198, 220), anchor="ra")
        for i, tt in enumerate((20, 33, 45)):
            y = 1300 + i * 68
            draw.text((110, y), f"a {tt} s", font=fuente(40), fill=CREMA)
            draw.text((760, y), f"{pct_en(mediciones, 'a15-recto', tt):.0f} %",
                      font=fuente(44), fill=(255, 150, 90), anchor="ra")
            draw.text((970, y), f"{pct_en(mediciones, 'b15-arriba', tt):.0f} %",
                      font=fuente(44), fill=(120, 220, 160), anchor="ra")
        a7 = pct_en(mediciones, "a7-recto", 45)
        b7 = pct_en(mediciones, "b7-arriba", 45)
        texto_centrado(draw, 1560,
                       f"A 7° queda mucho más: {a7:.0f} % contra {b7:.0f} %",
                       fuente(40), (255, 210, 130))
        for i, linea in enumerate(envolver(
                draw, "Comenta TEJADO y te compartimos la simulación y su "
                "código público en GitHub", fuente(42), 960)):
            texto_centrado(draw, 1650 + i * 56, linea, fuente(42), DORADO)
    return img


def main():
    """Renderiza todos los fotogramas y codifica con la música."""
    datos, mediciones = cargar()
    logo = cargar_logo()
    tarjeta = Image.open(os.path.join(
        BASE, "tarjeta-suscripcion-oficial.png")).convert("RGB")
    assert tarjeta.size == (W, H), tarjeta.size
    salida = os.path.join(BASE, "ventana-tejado-humo-9x16-v100.mp4")
    musica = os.path.join(BASE, "musica.wav")
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-stream_loop", "-1", "-i", musica,
           "-filter_complex",
           "[1:a]atrim=0:54,afade=t=out:st=51:d=3[a]",
           "-map", "0:v", "-map", "[a]", "-c:v", "libx264",
           "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-t", str(DUR),
           "-movflags", "+faststart", salida]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    estado = {}
    total = int(DUR * FPS)
    for n in range(total):
        img = fotograma(n / FPS, datos, mediciones, logo, tarjeta, estado)
        proc.stdin.write(img.tobytes())
        if n % 150 == 0:
            print(f"fotograma {n}/{total}", flush=True)
    proc.stdin.close()
    proc.wait()
    print("salida", salida, proc.returncode)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
