"""Genera las figuras del informe (esquema de conexión y arquitectura)."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent.parent / "img"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = "#1B2A41"
GREEN = "#1F8A5B"
GRAY = "#5A6472"
LIGHT = "#EEF2F7"
LIGHT_GREEN = "#E7F4EE"
RED = "#B03A2E"


def box(ax, x, y, w, h, title, sub="", fill=LIGHT, edge=NAVY, tsize=8.8, ssize=7.6):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.35,rounding_size=1.2",
            linewidth=1.1,
            edgecolor=edge,
            facecolor=fill,
            zorder=2,
        )
    )
    if sub:
        ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center",
                fontsize=tsize, color=NAVY, fontweight="bold", zorder=3)
        ax.text(x + w / 2, y + h * 0.29, sub, ha="center", va="center",
                fontsize=ssize, color=GRAY, zorder=3, linespacing=1.4)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=tsize, color=NAVY, fontweight="bold", zorder=3,
                linespacing=1.4)


def arrow(ax, start, end, label="", color=NAVY, dashed=False, lpos=None, lsize=7.4):
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=9,
            linewidth=1.1,
            color=color,
            linestyle="--" if dashed else "-",
            shrinkA=1,
            shrinkB=1,
            zorder=1,
        )
    )
    if label:
        lx, ly = lpos if lpos else ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
        ax.text(
            lx, ly, label,
            ha="center", va="center",
            fontsize=lsize, color=color, linespacing=1.3,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="none"),
            zorder=4,
        )


def figure1():
    fig, ax = plt.subplots(figsize=(6.3, 3.15))
    ax.set_xlim(0, 102)
    ax.set_ylim(0, 47)
    ax.axis("off")

    box(ax, 1, 18, 18, 18, "Vehículo", "Terios 2007\nOBD-II 4, 5, 16")
    box(ax, 21.5, 18, 18, 18, "ELM327", "Mini v1.5\nBluetooth Classic", fill=LIGHT_GREEN, edge=GREEN)
    box(ax, 42, 18, 18, 18, "ESP32", "WROOM-32\nFirmware 1.6.0-u4")
    box(ax, 62.5, 18, 18, 18, "AWS", "IoT Core\nDynamoDB + API", fill="#EAF0F8")
    box(ax, 83, 18, 18, 18, "App Android", "Compose\nHTTPS + JWT", fill=LIGHT_GREEN, edge=GREEN)
    box(ax, 42, 2.5, 18, 9.5, "Alimentación", "USB 5 V\n(batería o 12 V → 5 V)", fill="#F7F7F7", edge=GRAY, tsize=8.0, ssize=7.0)

    arrow(ax, (19.3, 27), (21.2, 27))
    arrow(ax, (39.8, 27), (41.7, 27), color=GREEN, dashed=True)
    arrow(ax, (60.3, 27), (62.2, 27))
    arrow(ax, (80.8, 27), (82.7, 27), color=GREEN)

    ax.text(20.25, 39.6, "OBD-II\nISO 15765-4", ha="center", va="center", fontsize=7.4, color=NAVY, linespacing=1.3)
    ax.text(40.75, 39.6, "Bluetooth\nSPP", ha="center", va="center", fontsize=7.4, color=GREEN, linespacing=1.3)
    ax.text(61.25, 39.6, "WiFi 2,4 GHz\nMQTT/TLS 8883", ha="center", va="center", fontsize=7.4, color=NAVY, linespacing=1.3)
    ax.text(81.75, 39.6, "HTTPS\nBearer JWT", ha="center", va="center", fontsize=7.4, color=GREEN, linespacing=1.3)

    ax.plot([51, 51], [12.4, 17.6], color=GRAY, linewidth=1.0, linestyle=(0, (3, 3)), zorder=1)
    ax.text(52.2, 15.0, "5 V", fontsize=6.9, color=GRAY, ha="left", va="center")

    fig.savefig(OUT / "esquema_conexion.png", dpi=300, facecolor="white",
                bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)


def figure2():
    fig, ax = plt.subplots(figsize=(6.3, 4.7))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 70)
    ax.axis("off")

    # Plano del vehículo.
    box(ax, 2, 1, 44, 10, "Vehículo + ELM327", "Sensores originales · ISO 15765-4 CAN")
    box(ax, 2, 18, 44, 10, "ESP32-WROOM-32", "Lectura OBD · HMAC-SHA256 · NVS", fill=LIGHT_GREEN, edge=GREEN)
    box(ax, 2, 35, 44, 10, "AWS IoT Core", "Regla SQL sobre u4/telemetry/+", fill="#EAF0F8")
    box(ax, 2, 52, 44, 10, "DynamoDB u4_telemetry", "deviceId (S) · ts (N) · 11 atributos", fill="#EAF0F8")

    arrow(ax, (24, 11.4), (24, 17.6), "Bluetooth Classic\n+ consultas AT", color=GREEN, dashed=True, lpos=(24, 14.5))
    arrow(ax, (24, 28.4), (24, 34.6), "MQTT/TLS 8883\nX.509", lpos=(24, 31.5))
    arrow(ax, (24, 45.4), (24, 51.6), "INSERT", lpos=(24, 48.5))

    # Plano del usuario.
    box(ax, 54, 1, 44, 10, "App Android", "Login · Monitoreo · Historial · Alertas", fill=LIGHT_GREEN, edge=GREEN)
    box(ax, 54, 18, 44, 10, "API Gateway", "HTTP API · throttling por ruta", fill="#EAF0F8")
    box(ax, 54, 35, 44, 10, "Lambda u4-api", "register · login · status · history · health", fill="#EAF0F8")
    box(ax, 54, 52, 44, 10, "DynamoDB u4_users", "rut (S) · PBKDF2 · JWT HS256", fill="#EAF0F8")

    arrow(ax, (76, 11.4), (76, 17.6), "HTTPS\nBearer JWT", color=GREEN, lpos=(76, 14.5))
    arrow(ax, (76, 28.4), (76, 34.6), "Invoke", lpos=(76, 31.5))
    arrow(ax, (76, 45.4), (76, 51.6), "valida usuario", lpos=(76, 48.5))

    # Lectura de telemetría desde la Lambda hacia DynamoDB.
    arrow(ax, (53.6, 40.0), (46.6, 55.0), "Query / Scan", color=RED, lpos=(50.2, 47.5), lsize=6.8)

    ax.plot([50, 50], [0, 64], color="#C9D1DB", linewidth=0.9, linestyle=(0, (4, 4)), zorder=0)
    ax.text(26, 67.5, "Plano del vehículo", ha="center", va="center", fontsize=7.6, color=GRAY)
    ax.text(76, 67.5, "Plano del usuario", ha="center", va="center", fontsize=7.6, color=GRAY)

    fig.savefig(OUT / "arquitectura.png", dpi=300, facecolor="white",
                bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)


if __name__ == "__main__":
    figure1()
    figure2()
    for name in ("esquema_conexion.png", "arquitectura.png"):
        print(name, (OUT / name).stat().st_size, "bytes")
