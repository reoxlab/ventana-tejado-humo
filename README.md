# ventana-tejado-humo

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
| 20 s | 68.7 % | 64.7 % |
| 33 s | 65.2 % | 68.1 % |
| 45 s | 52.7 % | 59.8 % |

A 7° y 45 s: recto 76.2 %, arriba 83.4 %.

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
