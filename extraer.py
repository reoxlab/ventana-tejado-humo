#!/usr/bin/env python3
"""Extrae campos y mediciones de los casos ventana-tejado-humo.

Lee humo/U/T de cada tiempo escrito, calcula el porcentaje del humo
exhalado que queda dentro del atico (integral del escalar dentro entre
flujo inyectado acumulado por la boca) y guarda rejillas npz para render.
"""
import json
import math
import os
import re

import numpy as np

BASE = os.path.expanduser("~/ventana-tejado-humo-sim")
CASOS = ["a15-recto", "b15-arriba", "a7-recto", "b7-arriba"]
BOCANADAS = [(3.0, 5.0), (15.0, 17.0), (27.0, 29.0)]
# Flujo de escalar inyectado: U=2 m/s, ranura 0.075x0.075 m, dz=0.1 m,
# direccion 20 o 70 grados: factor (|ux|+|uy|) identico en ambos casos.
FLUJO = {"a15-recto": 2.0 * 0.075 * 0.1,
         "b15-arriba": 2.0 * math.sin(math.radians(70)) * 0.075 * 0.1,
         "a7-recto": 2.0 * 0.075 * 0.1,
         "b7-arriba": 2.0 * math.sin(math.radians(70)) * 0.0668 * 0.1}


def leer_escalar(ruta, n):
    """Lee internalField escalar (uniforme o lista) de un campo OpenFOAM."""
    texto = open(ruta).read()
    m = re.search(r"internalField\s+uniform\s+([-\d.e+]+)\s*;", texto)
    if m:
        return np.full(n, float(m.group(1)))
    m = re.search(r"internalField\s+nonuniform[^(]*\(\s*([^)]*)\)", texto, re.S)
    return np.fromstring(m.group(1), sep=" ")


def leer_vector(ruta, n):
    """Lee internalField vectorial de un campo OpenFOAM."""
    texto = open(ruta).read()
    m = re.search(r"internalField\s+uniform\s+\(([-\d.e+ ]+)\)\s*;", texto)
    if m:
        v = np.fromstring(m.group(1), sep=" ")
        return np.tile(v[:2], (n, 1))
    m = re.search(r"internalField\s+nonuniform[^(]*\(\s*(.*?)\)\s*;",
                  texto, re.S)
    vals = np.fromstring(m.group(1).replace("(", " ").replace(")", " "),
                         sep=" ")
    return vals.reshape(-1, 3)[:, :2]


def exhalado(t, caso):
    """Escalar total inyectado por la boca hasta el tiempo t."""
    total = 0.0
    for a, b in BOCANADAS:
        total += FLUJO[caso] * max(0.0, min(t, b) - a)
    return total


def procesar(caso):
    """Procesa un caso: serie de porcentajes y rejillas para el render."""
    meta = np.load(os.path.join(BASE, caso + "-celdas.npz"))
    ij, vol, dentro = meta["ij"], meta["vol"], meta["dentro"]
    xs, ys = meta["xs"], meta["ys"]
    nx, ny = len(xs) - 1, len(ys) - 1
    n = len(vol)
    tiempos = sorted(
        float(d) for d in os.listdir(os.path.join(BASE, caso))
        if re.fullmatch(r"\d+(\.\d+)?", d)
        and os.path.exists(os.path.join(BASE, caso, d, "humo")))
    humo_g, u_g, v_g, t_g, serie = [], [], [], [], []
    for t in tiempos:
        carpeta = os.path.join(BASE, caso, ("%g" % t))
        if not os.path.isdir(carpeta):
            # OpenFOAM escribe con precision general; buscar coincidencia.
            for d in os.listdir(os.path.join(BASE, caso)):
                if re.fullmatch(r"\d+(\.\d+)?", d) and abs(float(d) - t) < 1e-9:
                    carpeta = os.path.join(BASE, caso, d)
        humo = leer_escalar(os.path.join(carpeta, "humo"), n)
        vel = leer_vector(os.path.join(carpeta, "U"), n)
        temp = leer_escalar(os.path.join(carpeta, "T"), n)
        dentro_masa = float((humo[dentro] * vol[dentro]).sum())
        exh = exhalado(t, caso)
        pct = 100.0 * dentro_masa / exh if exh > 0 else 0.0
        serie.append({"t": t, "pct_dentro": pct,
                      "masa_dentro": dentro_masa, "exhalado": exh,
                      "humo_max_dentro": float(humo[dentro].max()),
                      "vel_max": float(np.hypot(vel[:, 0], vel[:, 1]).max())})
        for destino, valores in ((humo_g, humo), (u_g, vel[:, 0]),
                                 (v_g, vel[:, 1]), (t_g, temp)):
            rejilla = np.full((ny, nx), np.nan, dtype=np.float32)
            rejilla[ij[:, 1], ij[:, 0]] = valores
            destino.append(rejilla)
    np.savez_compressed(
        os.path.join(BASE, caso + "-campos.npz"),
        tiempos=np.array(tiempos), xs=xs, ys=ys,
        humo=np.array(humo_g), u=np.array(u_g), v=np.array(v_g),
        temp=np.array(t_g))
    print(caso, "tiempos", len(tiempos),
          " ".join(f"{s['t']:.0f}s:{s['pct_dentro']:.1f}%"
                    for s in serie if s["t"] in (10, 20, 33, 45, 48)))
    return serie


def main():
    """Procesa los cuatro casos y guarda mediciones.json."""
    mediciones = {caso: procesar(caso) for caso in CASOS}
    with open(os.path.join(BASE, "mediciones.json"), "w") as f:
        json.dump(mediciones, f, indent=1)
    print("flujo inyectado", FLUJO)


if __name__ == "__main__":
    main()
