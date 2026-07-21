"""
Fase 2.d (sequia) - Graficas presentables (figuras finales) del bloque de
sequia. SOLO grafica a partir de las tablas CSV ya generadas por
irf_sequia_02d.py -no se re-estima ninguna LP aqui-. Guarda en
outputs/sequia/irf/figuras_finales/.

Nota sobre la Figura 3 (efecto acumulado): la banda de confianza NO se
incluye. La suma acumulada de beta_j (j=0..h) es una combinacion lineal de
coeficientes estimados en regresiones SEPARADAS por horizonte, cada una con
su propia muestra y su propia estructura de autocorrelacion HAC -las tablas
guardadas por irf_sequia_02d.py solo tienen el SE de cada beta_h por
separado, no la covarianza cruzada entre beta_i y beta_j (i!=j)-. Calcular
una banda correcta para la suma exigiria reestimar conjuntamente (ej. un
sistema de ecuaciones apiladas con su matriz de varianzas-covarianzas
completa), que es precisamente el tipo de re-estimacion que este script NO
debe hacer. Se omite la banda y se documenta, tal como se pidio.
"""
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent.parent
IRF = BASE / "outputs" / "sequia" / "irf"
OUT = IRF / "figuras_finales"
OUT.mkdir(parents=True, exist_ok=True)

DPI = 300
MEDIDAS = ["dsci", "ext_D0mas", "int_D2mas"]
VARIANTES = ["niveles", "diferencia"]
UNIDADES = {
    "dsci": "DSCI (puntos por unidad de RONI)",
    "ext_D0mas": "% area D0+ (puntos por unidad de RONI)",
    "int_D2mas": "% area D2+ (puntos por unidad de RONI)",
}

archivos = []


def cargar(medida, variante, p=3):
    return pd.read_csv(IRF / f"irf_{medida}_{variante}_p{p}_tabla.csv")


# ---------------------------------------------------------------------------
# 1. Rejilla 3x2 -- panorama completo
# ---------------------------------------------------------------------------
fig, axes = plt.subplots(3, 2, figsize=(13, 13), sharex=True)
for i, medida in enumerate(MEDIDAS):
    for j, variante in enumerate(VARIANTES):
        t = cargar(medida, variante, 3)
        ax = axes[i, j]
        ax.plot(t["h"], t["beta"], color="teal", marker="o", markersize=3, linewidth=1.3)
        ax.fill_between(t["h"], t["ic_low"], t["ic_high"], color="teal", alpha=0.2)
        ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
        ax.set_title(f"{medida} ({variante})", fontsize=10)
        if j == 0:
            ax.set_ylabel(UNIDADES[medida], fontsize=7)
        if i == 2:
            ax.set_xlabel("Horizonte h (meses)")

        if medida == "ext_D0mas" and variante == "diferencia":
            fila8 = t[t["h"] == 8].iloc[0]
            ax.scatter([8], [fila8["beta"]], s=90, facecolors="none",
                       edgecolors="crimson", linewidths=1.8, zorder=5)
            ax.annotate("h=8: β=-10.55*", xy=(8, fila8["beta"]),
                        xytext=(10.5, fila8["beta"] - 6), fontsize=8, color="crimson",
                        arrowprops=dict(arrowstyle="->", color="crimson", lw=0.9))

fig.suptitle("IRF RONI -> sequia nacional (LP, p=3, HAC, control: dummy metodologia 2016)", fontsize=12)
fig.tight_layout(rect=[0, 0, 1, 0.96])
p1 = OUT / "01_rejilla_3x2_sequia.png"
fig.savefig(p1, dpi=DPI)
plt.close(fig)
archivos.append((p1.name, "Panorama de las 6 IRF (3 series x 2 variantes, h=0..18); h=8 de ext_D0mas/diferencia marcado con circulo rojo."))

# ---------------------------------------------------------------------------
# 2. Figura individual del hallazgo -- ext_D0mas / diferencia
# ---------------------------------------------------------------------------
t_hallazgo = cargar("ext_D0mas", "diferencia", 3)
fila8 = t_hallazgo[t_hallazgo["h"] == 8].iloc[0]

fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(t_hallazgo["h"], t_hallazgo["beta"], color="teal", marker="o", markersize=4, linewidth=1.6, label=r"$\beta_h$")
ax.fill_between(t_hallazgo["h"], t_hallazgo["ic_low"], t_hallazgo["ic_high"], color="teal", alpha=0.2, label="IC 95% (HAC)")
ax.axhline(0, color="grey", linewidth=0.9, linestyle="--")

ax.scatter([8], [fila8["beta"]], s=110, facecolors="none", edgecolors="crimson", linewidths=2, zorder=5)
ax.annotate(
    "β = -10.55, IC95% (-18.8, -2.3)\nrobusto a p=2/3/9",
    xy=(8, fila8["beta"]), xytext=(11.5, fila8["beta"] - 8),
    fontsize=10, color="crimson",
    arrowprops=dict(arrowstyle="->", color="crimson", lw=1.1),
)

ax.set_xlabel("Horizonte h (meses)")
ax.set_ylabel(UNIDADES["ext_D0mas"])
ax.set_title(
    "Un choque de RONI (hacia El Nino) reduce la extension de sequia ~8 meses despues\n"
    "LP, 1a diferencia, ventana 2003-2026, n=280",
    fontsize=12,
)
ax.legend(loc="upper right", fontsize=9)
fig.tight_layout()
p2 = OUT / "02_hallazgo_ext_D0mas_diferencia.png"
fig.savefig(p2, dpi=DPI)
plt.close(fig)
archivos.append((p2.name, "Figura individual del hallazgo principal: IRF de ext_D0mas/diferencia con el pico de h=8 anotado."))

# ---------------------------------------------------------------------------
# 3. Figura del efecto acumulado -- historia transitoria
# ---------------------------------------------------------------------------
t_hallazgo = t_hallazgo.sort_values("h").reset_index(drop=True)
cum = t_hallazgo["beta"].cumsum()
h = t_hallazgo["h"]

i_min = cum.idxmin()
h_min, v_min = int(h.iloc[i_min]), cum.iloc[i_min]
v_h12 = float(cum[h == 12].iloc[0])

fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(h, cum, color="darkorange", marker="o", markersize=4, linewidth=1.8)
ax.axhline(0, color="grey", linewidth=0.9, linestyle="--")

ax.scatter([h_min], [v_min], s=110, facecolors="none", edgecolors="darkorange", linewidths=2, zorder=5)
ax.annotate(f"minimo: {v_min:.1f} en h={h_min}", xy=(h_min, v_min), xytext=(h_min + 1.5, v_min - 3),
            fontsize=9, color="darkorange", arrowprops=dict(arrowstyle="->", color="darkorange", lw=0.9))

ax.scatter([12], [v_h12], s=110, facecolors="none", edgecolors="black", linewidths=2, zorder=5)
ax.annotate(f"retorno a ~0: {v_h12:.1f} en h=12", xy=(12, v_h12), xytext=(13, v_h12 + 4),
            fontsize=9, color="black", arrowprops=dict(arrowstyle="->", color="black", lw=0.9))

ax.set_xlabel("Horizonte h (meses)")
ax.set_ylabel("Suma acumulada de beta_j, j=0..h (puntos de indice)")
ax.set_title("Efecto acumulado sobre el nivel de sequia: caida transitoria, recuperacion hacia el mes 12", fontsize=12)
fig.text(0.5, 0.01,
         "Nota: sin banda de confianza -- la suma de betas de regresiones separadas por horizonte "
         "no tiene un SE directo en las tablas existentes (ver docstring del script). No se re-estimo "
         "para no salir del alcance de esta tarea (solo graficar lo ya calculado).",
         ha="center", fontsize=7.5, color="dimgrey", wrap=True)
fig.tight_layout(rect=[0, 0.05, 1, 1])
p3 = OUT / "03_efecto_acumulado_ext_D0mas.png"
fig.savefig(p3, dpi=DPI)
plt.close(fig)
archivos.append((p3.name, "Suma acumulada de beta_h de ext_D0mas/diferencia: caida hasta h=8, retorno a ~0 en h=12 (sin banda, ver nota en el pie)."))

# ---------------------------------------------------------------------------
# 4. Robustez visual -- p=2/3/9 superpuestas
# ---------------------------------------------------------------------------
t_p2 = cargar("ext_D0mas", "diferencia", 2)
t_p3 = cargar("ext_D0mas", "diferencia", 3)
t_p9 = cargar("ext_D0mas", "diferencia", 9)

fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(t_p2["h"], t_p2["beta"], color="steelblue", linewidth=1.6, linestyle="--", marker="o", markersize=3, label="p=2")
ax.plot(t_p3["h"], t_p3["beta"], color="teal", linewidth=2.2, marker="o", markersize=3, label="p=3")
ax.plot(t_p9["h"], t_p9["beta"], color="indianred", linewidth=1.6, linestyle=":", marker="o", markersize=3, label="p=9")
ax.axhline(0, color="grey", linewidth=0.9, linestyle="--")

ax.annotate("h=8: -10.15 / -10.55 / -10.54", xy=(8, -10.5), xytext=(9.5, -17),
            fontsize=9, color="black", arrowprops=dict(arrowstyle="->", color="black", lw=0.9))

ax.set_xlabel("Horizonte h (meses)")
ax.set_ylabel(UNIDADES["ext_D0mas"])
ax.set_title("El efecto en h=8 es estable a la eleccion de rezagos (p=2/3/9)", fontsize=12)
ax.legend(loc="upper right", fontsize=9)
fig.tight_layout()
p4 = OUT / "04_robustez_p_ext_D0mas.png"
fig.savefig(p4, dpi=DPI)
plt.close(fig)
archivos.append((p4.name, "Las 3 IRF (p=2,3,9) de ext_D0mas/diferencia superpuestas sin bandas: coinciden en h=8, divergen como ruido en el resto."))

# ---------------------------------------------------------------------------
# Listado final
# ---------------------------------------------------------------------------
print("Archivos generados en outputs/sequia/irf/figuras_finales/:")
for nombre, desc in archivos:
    print(f"  - {nombre}: {desc}")
