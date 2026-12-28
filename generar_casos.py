#!/usr/bin/env python3
"""Genera casos OpenFOAM 2D: atico, ventana de tejado basculante e humo.

Seccion 2D a traves de la bisagra. Tejado 45 grados, ventana 1.18 m de
largo en la pendiente, apertura 15 o 7 grados, interior 21 C, exterior
0 C, sin viento. Tres bocanadas por una ranura (boca) cada 12 s:
recto (horizontal) o hacia arriba. Humo = escalar pasivo (scalarTransport).
Malla estructurada no uniforme con solidos recortados, polyMesh propio.
"""
import json
import math
import os
import shutil

import numpy as np

BASE = os.path.expanduser("~/ventana-tejado-humo-sim")
DZ = 0.1
BOCANADAS = [(3.0, 5.0), (15.0, 17.0), (27.0, 29.0)]  # inicios cada 12 s, 2 s
U_SOPLO = 2.0  # m/s en la ranura equivalente


def ejes(fino=False):
    """Devuelve lineas de malla x e y, finas cerca de ventana/persona."""
    def tramo(a, b, h):
        """Lineas de a a b con paso h (sin repetir el extremo inicial)."""
        n = max(1, int(round((b - a) / h)))
        return [a + (b - a) * i / n for i in range(1, n + 1)]

    if fino:
        xs = [-3.0] + tramo(-3.0, -0.6, 0.08) + tramo(-0.6, 0.2, 0.025) \
            + tramo(0.2, 2.2, 0.0167) + tramo(2.2, 3.6, 0.025) \
            + tramo(3.6, 9.0, 0.08)
        ys = [0.0] + tramo(0.0, 0.7, 0.07) + tramo(0.7, 1.7, 0.025) \
            + tramo(1.7, 3.1, 0.0167) + tramo(3.1, 3.7, 0.025) \
            + tramo(3.7, 7.0, 0.08)
    else:
        xs = [-3.0] + tramo(-3.0, -0.6, 0.08) + tramo(-0.6, 3.6, 0.025) \
            + tramo(3.6, 9.0, 0.08)
        ys = [0.0] + tramo(0.0, 0.7, 0.07) + tramo(0.7, 3.7, 0.025) \
            + tramo(3.7, 7.0, 0.08)
    return np.array(xs), np.array(ys)


def dist_segmento(px, py, ax, ay, bx, by):
    """Distancia de un punto al segmento AB y parametro s en [0,1]."""
    vx, vy = bx - ax, by - ay
    t = ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy)), t


def tipo_solido(x, y, apertura_deg):
    """Clasifica el centro de celda: None=fluido, 'boca' o 'pared'."""
    # Ranura de la boca, pegada a la cabeza.
    if 1.45 <= x <= 1.52 and 1.48 <= y <= 1.56:
        return "boca"
    # Persona sentada: cabeza, torso, muslos, espinillas y banco.
    if math.hypot(x - 1.64, y - 1.52) < 0.115:
        return "pared"
    if 1.56 <= x <= 1.86 and 0.62 <= y <= 1.44:      # torso
        return "pared"
    if 1.30 <= x <= 1.86 and 0.50 <= y <= 0.68:      # muslos
        return "pared"
    if 1.30 <= x <= 1.46 and 0.05 <= y <= 0.56:      # espinillas
        return "pared"
    if 1.52 <= x <= 2.10 and 0.40 <= y <= 0.52:      # banco
        return "pared"
    if 1.95 <= x <= 2.05 and 0.0 <= y <= 0.42:       # pata del banco
        return "pared"
    # Muros verticales del atico.
    if -0.16 <= x <= 0.0 and y <= 1.38:
        return "pared"
    if 6.0 <= x <= 6.16 and y <= 1.38:
        return "pared"
    # Pendiente izquierda 45 grados, con hueco de ventana s en [1.20, 2.38].
    d, t = dist_segmento(x, y, -0.25, 0.95, 3.0, 4.2)
    s = t * math.hypot(3.25, 3.25)
    if d < 0.045 and not (1.20 <= s <= 2.38):
        return "pared"
    # Hoja basculante: bisagra central, gira apertura_deg (abajo entra,
    # arriba sale); largo 1.18 m.
    hx, hy = -0.25 + 1.79 * math.cos(math.radians(45)), \
        0.95 + 1.79 * math.sin(math.radians(45))
    ang = math.radians(45 + apertura_deg)
    ax, ay = hx - 0.59 * math.cos(ang), hy - 0.59 * math.sin(ang)
    bx, by = hx + 0.59 * math.cos(ang), hy + 0.59 * math.sin(ang)
    d2, _ = dist_segmento(x, y, ax, ay, bx, by)
    if d2 < 0.020:
        return "pared"
    # Pendiente derecha 45 grados.
    d3, _ = dist_segmento(x, y, 3.0, 4.2, 6.25, 0.95)
    if d3 < 0.045:
        return "pared"
    return None


def dentro_atico(x, y):
    """True si el punto esta dentro del volumen del atico."""
    if not (0.0 < x < 6.0 and 0.0 < y):
        return False
    techo = 1.2 + (x if x < 3.0 else 6.0 - x)
    return y < techo


def construir_malla(apertura_deg, cara_boca="oeste", fino=False):
    """Crea celdas fluidas y caras; devuelve datos para polyMesh y render."""
    xs, ys = ejes(fino)
    nx, ny = len(xs) - 1, len(ys) - 1
    cx = 0.5 * (xs[:-1] + xs[1:])
    cy = 0.5 * (ys[:-1] + ys[1:])
    solido = {}
    for j in range(ny):
        for i in range(nx):
            t = tipo_solido(cx[i], cy[j], apertura_deg)
            if t:
                solido[(i, j)] = t
    indice = {}
    centros = []
    for j in range(ny):
        for i in range(nx):
            if (i, j) not in solido:
                indice[(i, j)] = len(centros)
                centros.append((cx[i], cy[j], i, j))
    # Puntos: dos capas z (0 y DZ) por cada nodo (i,j) de la rejilla.
    def pid(i, j, k):
        """Id de punto de rejilla en la capa k."""
        return k * len(xs) * len(ys) + j * len(xs) + i

    puntos = [(x, y, z) for z in (0.0, DZ) for y in ys for x in xs]
    internas = []   # (puntos, owner, neighbour)
    parches = {"lejos": [], "suelo": [], "paredes": [], "boca": [],
               "frente": [], "fondo": []}
    for (i, j), c in indice.items():
        # Caras frente/fondo (empty).
        parches["fondo"].append(
            ([pid(i, j, 0), pid(i, j + 1, 0), pid(i + 1, j + 1, 0),
              pid(i + 1, j, 0)], c))
        parches["frente"].append(
            ([pid(i, j, 1), pid(i + 1, j, 1), pid(i + 1, j + 1, 1),
              pid(i, j + 1, 1)], c))
        # Vecinos este y norte: cara interna o de contorno.
        for di, dj, cara in (
                (1, 0, [pid(i + 1, j, 0), pid(i + 1, j + 1, 0),
                        pid(i + 1, j + 1, 1), pid(i + 1, j, 1)]),
                (0, 1, [pid(i, j + 1, 0), pid(i, j + 1, 1),
                        pid(i + 1, j + 1, 1), pid(i + 1, j + 1, 0)])):
            v = (i + di, j + dj)
            if v in indice:
                internas.append((cara, c, indice[v]))
            else:
                registrar(parches, cara, c, v, solido, nx, ny, di, dj, cara_boca)
        # Vecinos oeste y sur solo si son contorno (la interna ya la
        # registro el vecino como su este/norte).
        for di, dj, cara in (
                (-1, 0, [pid(i, j, 0), pid(i, j, 1),
                         pid(i, j + 1, 1), pid(i, j + 1, 0)]),
                (0, -1, [pid(i, j, 0), pid(i + 1, j, 0),
                         pid(i + 1, j, 1), pid(i, j, 1)])):
            v = (i + di, j + dj)
            if v not in indice:
                registrar(parches, cara, c, v, solido, nx, ny, di, dj, cara_boca)
    return xs, ys, centros, puntos, internas, parches


def registrar(parches, cara, celda, vecino, solido, nx, ny, di, dj,
              cara_boca="oeste"):
    """Asigna una cara de contorno a su parche segun el vecino."""
    i, j = vecino
    if j < 0:
        nombre = "suelo"
    elif i < 0 or i >= nx or j >= ny:
        nombre = "lejos"
    elif solido.get(vecino) == "boca" and (
            (cara_boca == "oeste" and di == 1)
            or (cara_boca == "norte" and dj == -1)):
        nombre = "boca"  # ranura orientada segun la direccion del soplo
    else:
        nombre = "paredes"
    parches[nombre].append((cara, celda))


def cabecera(clase, objeto, ubicacion):
    """Cabecera FoamFile estandar."""
    return (f"FoamFile\n{{\n    format      ascii;\n    class       {clase};\n"
            f"    location    \"{ubicacion}\";\n    object      {objeto};\n}}\n")


def escribir_malla(caso, puntos, internas, parches):
    """Escribe constant/polyMesh del caso."""
    d = os.path.join(caso, "constant", "polyMesh")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "points"), "w") as f:
        f.write(cabecera("vectorField", "points", "constant/polyMesh"))
        f.write(f"{len(puntos)}\n(\n")
        for x, y, z in puntos:
            f.write(f"({x:.6f} {y:.6f} {z:.6f})\n")
        f.write(")\n")
    orden = ["boca", "paredes", "suelo", "lejos", "frente", "fondo"]
    caras = [(p, o, n) for p, o, n in internas]
    inicios = {}
    for nombre in orden:
        inicios[nombre] = len(caras)
        caras += [(p, o, -1) for p, o in parches[nombre]]
    with open(os.path.join(d, "faces"), "w") as f:
        f.write(cabecera("faceList", "faces", "constant/polyMesh"))
        f.write(f"{len(caras)}\n(\n")
        for p, _, _ in caras:
            f.write("4(" + " ".join(map(str, p)) + ")\n")
        f.write(")\n")
    with open(os.path.join(d, "owner"), "w") as f:
        f.write(cabecera("labelList", "owner", "constant/polyMesh"))
        f.write(f"{len(caras)}\n(\n")
        for _, o, _ in caras:
            f.write(f"{o}\n")
        f.write(")\n")
    with open(os.path.join(d, "neighbour"), "w") as f:
        f.write(cabecera("labelList", "neighbour", "constant/polyMesh"))
        f.write(f"{len(internas)}\n(\n")
        for _, _, n in internas:
            f.write(f"{n}\n")
        f.write(")\n")
    tipos = {"frente": "empty", "fondo": "empty", "paredes": "wall", "suelo": "wall"}
    with open(os.path.join(d, "boundary"), "w") as f:
        f.write(cabecera("polyBoundaryMesh", "boundary",
                         "constant/polyMesh"))
        f.write(f"{len(orden)}\n(\n")
        for nombre in orden:
            f.write(f"    {nombre}\n    {{\n"
                    f"        type            {tipos.get(nombre, 'patch')};\n"
                    f"        nFaces          {len(parches[nombre])};\n"
                    f"        startFace       {inicios[nombre]};\n    }}\n")
        f.write(")\n")
    return {n: len(parches[n]) for n in orden}


def tabla_bocanadas(valor_on, valor_off):
    """Tabla temporal con las tres bocanadas (rampa 0.1 s)."""
    filas = [(0.0, valor_off)]
    for a, b in BOCANADAS:
        filas += [(a - 0.1, valor_off), (a, valor_on),
                  (b, valor_on), (b + 0.1, valor_off)]
    filas.append((60.0, valor_off))
    cuerpo = "\n            ".join(f"({t} {v})" for t, v in filas)
    return f"table\n        (\n            {cuerpo}\n        )"


def campo(caso, nombre, clase, dims, interno, parches_bc):
    """Escribe un campo en 0/ con sus condiciones de contorno."""
    with open(os.path.join(caso, "0", nombre), "w") as f:
        f.write(cabecera(clase, nombre, "0"))
        f.write(f"dimensions      {dims};\ninternalField   {interno};\n"
                "boundaryField\n{\n")
        for parche, bc in parches_bc.items():
            f.write(f"    {parche}\n    {{\n{bc}\n    }}\n")
        f.write("}\n")


def escribir_caso(nombre, apertura_deg, direccion, cara_boca="oeste",
                  fino=False):
    """Crea el caso completo y guarda metadatos de celdas para medir."""
    caso = os.path.join(BASE, nombre)
    if os.path.exists(caso):
        shutil.rmtree(caso)
    for sub in ("0", "constant", "system"):
        os.makedirs(os.path.join(caso, sub))
    xs, ys, centros, puntos, internas, parches = construir_malla(apertura_deg, cara_boca, fino)
    ncaras = escribir_malla(caso, puntos, internas, parches)
    ux, uy = direccion
    vec_on = f"({ux * U_SOPLO:.4f} {uy * U_SOPLO:.4f} 0)"
    paredes_u = "        type            noSlip;"
    lejos_u = ("        type            pressureInletOutletVelocity;\n"
               "        value           uniform (0 0 0);")
    campo(caso, "U", "volVectorField", "[velocity]", "uniform (0 0 0)", {
        "boca": "        type            uniformFixedValue;\n"
                f"        uniformValue    {tabla_bocanadas(vec_on, '(0 0 0)')};\n"
                "        value           uniform (0 0 0);",
        "paredes": paredes_u, "suelo": paredes_u, "lejos": lejos_u,
        "frente": "        type            empty;",
        "fondo": "        type            empty;"})
    # Temperatura inicial no uniforme: 21 C dentro, 0 C fuera.
    t_ini = "nonuniform List<scalar>\n%d\n(\n%s\n)" % (
        len(centros),
        "\n".join("294.15" if dentro_atico(c[0], c[1]) else "273.15"
                  for c in centros))
    campo(caso, "T", "volScalarField", "[temperature]", t_ini, {
        "boca": "        type            uniformFixedValue;\n"
                f"        uniformValue    {tabla_bocanadas('310.15', '294.15')};\n"
                "        value           uniform 294.15;",
        "paredes": "        type            zeroGradient;",
        "suelo": "        type            zeroGradient;",
        "lejos": "        type            inletOutlet;\n"
                 "        inletValue      uniform 273.15;\n"
                 "        value           uniform 273.15;",
        "frente": "        type            empty;",
        "fondo": "        type            empty;"})
    campo(caso, "humo", "volScalarField", "[0 0 0 0 0 0 0]",
          "uniform 0", {
        "boca": "        type            uniformFixedValue;\n"
                f"        uniformValue    {tabla_bocanadas('1', '0')};\n"
                "        value           uniform 0;",
        "paredes": "        type            zeroGradient;",
        "suelo": "        type            zeroGradient;",
        "lejos": "        type            inletOutlet;\n"
                 "        inletValue      uniform 0;\n"
                 "        value           uniform 0;",
        "frente": "        type            empty;",
        "fondo": "        type            empty;"})
    campo(caso, "p", "volScalarField", "[1 -1 -2 0 0 0 0]", "uniform 100000", {
        p: "        type            calculated;\n"
           "        value           uniform 100000;"
        for p in ("boca", "paredes", "suelo", "lejos")} |
        {p: "        type            empty;" for p in ("frente", "fondo")})
    campo(caso, "p_rgh", "volScalarField", "[1 -1 -2 0 0 0 0]", "uniform 0", {
        "lejos": "        type            totalPressure;\n"
                 "        p0              uniform 0;\n"
                 "        value           uniform 0;",
        **{p: "        type            fixedFluxPressure;\n"
              "        value           uniform 0;"
           for p in ("boca", "paredes", "suelo")},
        **{p: "        type            empty;" for p in ("frente", "fondo")}})
    campo(caso, "k", "volScalarField", "[0 2 -2 0 0 0 0]",
          "uniform 0.001", {
        "boca": "        type            fixedValue;\n"
                "        value           uniform 0.01;",
        "paredes": "        type            kqRWallFunction;\n"
                   "        value           uniform 0.001;",
        "suelo": "        type            kqRWallFunction;\n"
                 "        value           uniform 0.001;",
        "lejos": "        type            inletOutlet;\n"
                 "        inletValue      uniform 0.001;\n"
                 "        value           uniform 0.001;",
        "frente": "        type            empty;",
        "fondo": "        type            empty;"})
    campo(caso, "epsilon", "volScalarField",
          "[0 2 -3 0 0 0 0]", "uniform 0.0001", {
        "boca": "        type            fixedValue;\n"
                "        value           uniform 0.001;",
        "paredes": "        type            epsilonWallFunction;\n"
                   "        value           uniform 0.0001;",
        "suelo": "        type            epsilonWallFunction;\n"
                 "        value           uniform 0.0001;",
        "lejos": "        type            inletOutlet;\n"
                 "        inletValue      uniform 0.0001;\n"
                 "        value           uniform 0.0001;",
        "frente": "        type            empty;",
        "fondo": "        type            empty;"})
    for nombre_c, dims in (("nut", "[0 2 -1 0 0 0 0]"),
                           ("alphat", "[1 -1 -1 0 0 0 0]")):
        campo(caso, nombre_c, "volScalarField", dims, "uniform 0", {
            **{p: "        type            calculated;\n"
                  "        value           uniform 0;"
               for p in ("boca", "lejos")},
            **{p: ("        type            nutkWallFunction;\n"
                   "        value           uniform 0;"
                   if nombre_c == "nut" else
                   "        type            compressible::alphatWallFunction;\n"
                   "        value           uniform 0;")
               for p in ("paredes", "suelo")},
            **{p: "        type            empty;"
               for p in ("frente", "fondo")}})
    escribir_constantes(caso)
    escribir_sistema(caso)
    # Metadatos: centro, volumen, dentro/fuera por celda.
    vol = np.array([(xs[c[2] + 1] - xs[c[2]]) * (ys[c[3] + 1] - ys[c[3]])
                    * DZ for c in centros])
    np.savez(os.path.join(BASE, nombre + "-celdas.npz"),
             centros=np.array([(c[0], c[1]) for c in centros]),
             ij=np.array([(c[2], c[3]) for c in centros]),
             vol=vol, xs=xs, ys=ys,
             dentro=np.array([dentro_atico(c[0], c[1]) for c in centros]))
    area_boca = ncaras["boca"]  # caras de 0.025 m x DZ aprox, se recalcula
    print(nombre, "celdas", len(centros), "caras", ncaras)
    return len(centros)


def escribir_constantes(caso):
    """Gravedad, propiedades (Boussinesq) y turbulencia k-epsilon."""
    archivos = {
        "g": cabecera("uniformDimensionedVectorField", "g", "constant")
        + "dimensions      [acceleration];\nvalue           (0 -9.81 0);\n",
        "momentumTransport": cabecera("dictionary", "momentumTransport",
                                      "constant")
        + "simulationType  RAS;\nRAS\n{\n    model           kEpsilon;\n"
          "    turbulence      on;\n}\n",
        "physicalProperties": cabecera("dictionary", "physicalProperties",
                                       "constant")
        + """thermoType
{
    type            heRhoThermo;
    mixture         pureMixture;
    transport       const;
    thermo          eConst;
    equationOfState Boussinesq;
    specie          specie;
    energy          sensibleInternalEnergy;
}
mixture
{
    specie { molWeight 28.9; }
    equationOfState { rho0 1.2; T0 283.15; beta 3.53e-03; }
    thermodynamics { Cv 717; hf 0; }
    transport { mu 1.8e-05; Pr 0.71; }
}
"""}
    for nombre, texto in archivos.items():
        with open(os.path.join(caso, "constant", nombre), "w") as f:
            f.write(texto)


def escribir_sistema(caso):
    """controlDict, esquemas, solucion y escalar pasivo del humo."""
    archivos = {
        "controlDict": cabecera("dictionary", "controlDict", "system")
        + """solver          fluid;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         48;
deltaT          0.002;
writeControl    runTime;
writeInterval   0.5;
purgeWrite      0;
writeFormat     ascii;
writePrecision  6;
writeCompression off;
timeFormat      general;
timePrecision   6;
runTimeModifiable true;
adjustTimeStep  yes;
maxCo           0.6;
maxDeltaT       0.05;
""",
        "functions": cabecera("dictionary", "functions", "system")
        + "#includeFunc scalarTransport\n",
        "scalarTransport": cabecera("dictionary", "scalarTransport", "system")
        + """#includeEtc "caseDicts/postProcessing/solvers/scalarTransport.cfg"
field           humo;
schemesField    k;
solverField     k;
diffusivity     viscosity;
alphal          1;
alphat          1.18;
writeControl    runTime;
writeInterval   0.5;
""",
        "fvSchemes": cabecera("dictionary", "fvSchemes", "system")
        + """ddtSchemes { default Euler; }
gradSchemes { default Gauss linear; }
divSchemes
{
    default none;
    div(phi,U) Gauss limitedLinearV 1;
    div(phi,e) Gauss limitedLinear 1;
    div(phi,k) Gauss limitedLinear 1;
    div(phi,epsilon) Gauss limitedLinear 1;
    div(phi,(p|rho)) Gauss linear;
    div(phi,K) Gauss linear;
    div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
""",
        "fvSolution": cabecera("dictionary", "fvSolution", "system")
        + """solvers
{
    "rho.*" { solver diagonal; }
    p_rgh
    {
        solver PCG; preconditioner DIC;
        tolerance 1e-8; relTol 0.01;
    }
    p_rghFinal { $p_rgh; relTol 0; }
    "(U|e|k|epsilon)"
    {
        solver PBiCGStab; preconditioner DILU;
        tolerance 1e-6; relTol 0.1;
    }
    "(U|e|k|epsilon)Final" { $U; relTol 0; }
}
PIMPLE
{
    momentumPredictor yes;
    nOuterCorrectors 1;
    nCorrectors 2;
    nNonOrthogonalCorrectors 0;
    pRefCell 0;
    pRefValue 0;
}
""",
        "decomposeParDict": cabecera("dictionary", "decomposeParDict",
                                     "system")
        + """numberOfSubdomains 3;
method          scotch;
"""}
    for nombre, texto in archivos.items():
        with open(os.path.join(caso, "system", nombre), "w") as f:
            f.write(texto)


def main():
    """Genera los cuatro casos: 15/7 grados x recto/arriba."""
    os.makedirs(BASE, exist_ok=True)
    recto = (-1.0, 0.0)
    arriba = (-math.cos(math.radians(70)), math.sin(math.radians(70)))
    resumen = {}
    for nombre, apertura, direccion, cara_boca, fino in (
            ("a15-recto", 15, recto, "oeste", False),
            ("b15-arriba", 15, arriba, "norte", False),
            ("a7-recto", 7, recto, "oeste", True),
            ("b7-arriba", 7, arriba, "norte", True)):
        resumen[nombre] = escribir_caso(nombre, apertura, direccion,
                                        cara_boca, fino)
    with open(os.path.join(BASE, "resumen.json"), "w") as f:
        json.dump(resumen, f, indent=1)
    print(resumen)


if __name__ == "__main__":
    main()
