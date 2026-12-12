"""Figures. Seabed panels use metres relative to the object, never coordinates."""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

def _extent(z, res):
    h = z.shape[0] // 2 * res
    return (-h, h, -h, h)


def _rise(ax, z, res, title):
    vmax = max(1.0, float(np.nanpercentile(z, 99.8)))
    im = ax.imshow(z, extent=_extent(z, res), cmap="magma", vmin=0, vmax=vmax)
    ax.set_facecolor("white")
    ax.set_title(title, fontsize=9)
    ax.set_xlabel("m east")
    ax.set_ylabel("m north")
    plt.colorbar(im, ax=ax, shrink=0.8, label="m above local seabed")


def panels(items, out, cols=3):
    """items: list of (rise array, res, title). One panel each."""
    rows = -(-len(items) // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(4.2 * cols, 3.6 * rows), squeeze=False)
    for ax in axes.flat[len(items):]:
        ax.axis("off")
    for ax, (z, res, title) in zip(axes.flat, items):
        _rise(ax, z, res, title)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def lead(z, res, backscatter, bs_res, out):
    """Relief, backscatter and a profile along the long axis of the unexplained object."""
    fig, ax = plt.subplots(1, 3, figsize=(13, 4.2))
    _rise(ax[0], z, res, "Height above local seabed (1 m grid)")
    im = ax[1].imshow(backscatter, extent=_extent(backscatter, bs_res), cmap="gray")
    ax[1].set_title("Backscatter, 300 kHz (2 m mosaic)", fontsize=9)
    ax[1].set_xlabel("m east")
    fig.colorbar(im, ax=ax[1], label="dB", shrink=0.8)
    k = z.shape[0] // 2
    i, j = np.unravel_index(np.nanargmax(z[k - 30:k + 31, k - 30:k + 31]), (61, 61))
    i, j = i + k - 30, j + k - 30
    x = (np.arange(z.shape[1]) - k) * res
    ax[2].plot(x, z[i, :], label="west-east through peak")
    ax[2].plot(-x, z[:, j], label="south-north through peak")
    ax[2].set_xlabel("m")
    ax[2].set_ylabel("m above local seabed")
    ax[2].set_title("Profiles", fontsize=9)
    ax[2].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def owen_map(outlines, lights, points, nominal, charted, out):
    """Reconstructed Ira H. Owen positions against modern survey coverage."""
    fig, ax = plt.subplots(figsize=(8, 6.5))
    for path in outlines:
        for f in json.loads(path.read_text())["features"]:
            g = f["geometry"]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for poly in polys:
                xy = np.asarray(poly[0])
                ax.fill(xy[:, 0], xy[:, 1], color="tab:blue", alpha=0.25, lw=0)
        x, y = np.asarray(polys[0][0]).mean(0)
        if -90.9 < x < -89.9 and 46.7 < y < 47.2:
            ax.text(x, y, path.name.split("_")[0], fontsize=8, color="navy", clip_on=True)
    ax.scatter(charted.lon, charted.lat, s=6, c="gray", label="charted wreck (ENC)")
    for name, (x, y) in lights.items():
        ax.plot(x, y, "k*", ms=10)
        ax.annotate(f"{name} Light", (x, y), xytext=(4, 4), textcoords="offset points", fontsize=8)
    for (conv, unit), g in points.groupby(["convention", "unit"]):
        ax.scatter(g.lon, g.lat, s=40, marker="o" if conv == "true" else "s",
                   facecolor="tab:red" if unit == "statute" else "none", edgecolor="tab:red",
                   label=f"{conv} east, {unit} miles")
    ax.plot(*nominal, "X", c="orange", ms=11, label="Wisconsin database position")
    ax.set_xlim(-90.9, -89.9)
    ax.set_ylim(46.7, 47.2)
    ax.set_aspect(1 / np.cos(np.radians(47)))
    ax.set_title("Ira H. Owen (lost 28 Nov 1905): reported positions vs. 2025 multibeam coverage\n"
                 "(blue = NOAA surveys H14197-H14201, H14006)", fontsize=10)
    ax.legend(fontsize=8, loc="upper right", framealpha=0.9)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def isolation_curve(scores, marks, out):
    """Ranked isolation scores for BlueTopo detections, with the known wrecks marked."""
    s = np.sort(scores)[::-1]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.semilogx(np.arange(1, len(s) + 1), s, c="gray")
    for name, rank in marks.items():
        ax.plot(rank, s[rank - 1], "o", c="tab:red")
        ax.annotate(name, (rank, s[rank - 1]), xytext=(6, 4), textcoords="offset points", fontsize=8)
    ax.set_xlabel("rank")
    ax.set_ylabel("height / (ring 95th percentile + 0.2 m)")
    ax.set_title(f"Isolation score of {len(s)} raised objects in modern BlueTopo cells", fontsize=10)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)
