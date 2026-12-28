#!/usr/bin/env python3
"""Genera texto de publicacion (5 redes) y README con cifras medidas."""
import json
import os

BASE = os.path.expanduser("~/ventana-tejado-humo-build")


def pct(mediciones, caso, t):
    """Porcentaje dentro en el instante t (lectura mas cercana)."""
    serie = mediciones[caso]
    return min(serie, key=lambda s: abs(s["t"] - t))["pct_dentro"]


def main():
    """Escribe texto-publicacion.md y README.md en la carpeta build."""
    with open(os.path.join(BASE, "mediciones.json")) as f:
        m = json.load(f)
    a20, b20 = pct(m, "a15-recto", 20), pct(m, "b15-arriba", 20)
    a33, b33 = pct(m, "a15-recto", 33), pct(m, "b15-arriba", 33)
    a45, b45 = pct(m, "a15-recto", 45), pct(m, "b15-arriba", 45)
    a7, b7 = pct(m, "a7-recto", 45), pct(m, "b7-arriba", 45)
    comun = (
        f"Ventana de tejado abierta 15° en invierno: 21 °C dentro, "
        f"0 °C fuera, sin viento. Simulamos tres bocanadas de humo "
        f"(marcador pasivo) soplando recto por debajo de la hoja y "
        f"hacia arriba, sobre la bisagra.\n\n"
        f"Humo que queda dentro, con su instante:\n"
        f"· a 20 s: recto {a20:.0f} % · arriba {b20:.0f} %\n"
        f"· a 33 s: recto {a33:.0f} % · arriba {b33:.0f} %\n"
        f"· a 45 s: recto {a45:.0f} % · arriba {b45:.0f} %\n\n"
        f"Con la ventana entreabierta a 7°, a 45 s quedan {a7:.0f} % "
        f"(recto) y {b7:.0f} % (arriba): la rendija manda.\n\n"
        f"El aire frío entra por la abertura inferior y el caliente "
        f"sale por la superior; la línea entre ambas queda cerca de "
        f"la bisagra. En nuestro ático, soplar arriba va delante a "
        f"20 s, pero a 45 s el recto deja menos: por eso cada "
        f"porcentaje lleva su instante.\n\n"
        f"Modelado con OpenFOAM 14, sección 2D, k-épsilon, "
        f"43 934 celdas a 15° y 58 711 a 7°.\n\n"
        f"Comenta TEJADO y te compartimos la simulación y su código "
        f"público en GitHub.\n\n"
        f"#ReoxLab #cfd #OpenFOAM #fisica #invierno #ventilacion")
    x = (f"Ventana de tejado a 15°: humo que queda dentro a 45 s, "
         f"soplando recto {a45:.0f} % y hacia arriba {b45:.0f} %. "
         f"A 7°: {a7:.0f} % contra {b7:.0f} %. Comenta TEJADO y te "
         f"compartimos la simulación y su código en GitHub. "
         f"#ReoxLab #cfd #OpenFOAM")
    assert len(x) <= 280, len(x)
    texto = "# ventana-tejado-humo — texto de publicación\n\n"
    for red in ("Facebook (Página Reox Lab)", "Instagram", "Threads",
                "YouTube"):
        texto += f"## {red}\n\n{comun}\n\n"
    texto += f"## X ({len(x)} caracteres)\n\n{x}\n"
    with open(os.path.join(BASE, "texto-publicacion.md"), "w") as f:
        f.write(texto)
    readme = f"""# ventana-tejado-humo

Serie Aire en casa en invierno — Reox Lab.

Ático bajo tejado de 45° con ventana basculante de eje central
(hoja de 1.18 m en la pendiente), abierta 15° y variante a 7°.
Interior 21 °C, exterior 0 °C, sin viento, puerta cerrada: la
ventana es la única abertura. Tres bocanadas cada 12 s a 2.0 m/s
por una ranura equivalente: A recto (horizontal, por debajo de la
hoja) y B hacia arriba (70°, sobre la bisagra). El humo es un
escalar pasivo (scalarTransport), no una dosis ni un olor.

Modelado con OpenFOAM 14 (solver fluid, Boussinesq, k-épsilon),
sección 2D a través de la bisagra. Malla estructurada no uniforme
con sólidos recortados: 43 934 celdas a 15° y 58 711 a 7°
(refinada junto a la ventana para resolver la rendija).

## Cifras medidas (% del humo exhalado que queda dentro)

| instante | A recto 15° | B arriba 15° |
|---|---|---|
| 20 s | {a20:.1f} % | {b20:.1f} % |
| 33 s | {a33:.1f} % | {b33:.1f} % |
| 45 s | {a45:.1f} % | {b45:.1f} % |

A 7° y 45 s: recto {a7:.1f} %, arriba {b7:.1f} %.

## Límites honestos

Sección 2D: la ventana del modelo es tan ancha como el cuarto, así
que el ático renueva el aire más rápido que uno real y en un ático
real quedaría más humo en ambos casos. Paredes adiabáticas, sin
viento, turbulencia k-épsilon. Se leen los primeros 48 s.

## Archivos

- `generar_casos.py` — genera los cuatro casos OpenFOAM.
- `extraer.py` — mediciones y campos para el render.
- `render.py` — vídeo 1080x1920, 30 fps.
- `mediciones.json` — serie completa de porcentajes.
"""
    with open(os.path.join(BASE, "README.md"), "w") as f:
        f.write(readme)
    print(texto)
    print("X caracteres:", len(x))


if __name__ == "__main__":
    main()
