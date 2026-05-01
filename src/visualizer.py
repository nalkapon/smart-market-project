# src/visualizer.py

import os

import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

from constants import (
    TASK_PICK,
    TASK_WAIT,
    TASK_WALK,
)


class MarketVisualizer:
    """Market yerleşimi ve zaman çizelgesi görsellerini üretir."""

    def __init__(self, market_env, reports_dir="reports"):
        self.market = market_env
        self.reports_dir = reports_dir
        os.makedirs(self.reports_dir, exist_ok=True)

        self.cmap = mcolors.ListedColormap(["white", "gray", "orange", "green"])
        self.norm = mcolors.BoundaryNorm([0, 1, 2, 3, 4], self.cmap.N)

    @staticmethod
    def _safe_show():
        """GUI kesintilerinde traceback basmadan pencereyi kapatır."""
        try:
            plt.show()
        except KeyboardInterrupt:
            print("Gorsel pencere kapatildi, calismaya devam ediliyor...")
        finally:
            plt.close()

    def haritayi_goster(self, path=None, save=True, show=True):
        """Market haritasını ve varsa ajan rotasını çizer."""
        plt.figure(figsize=(10, 10))
        plt.imshow(self.market.grid, cmap=self.cmap, norm=self.norm)

       
        for name, data in self.market.products.items():
            x, y = data["pos"]
            wait = data["wait_time"]
            renk = "darkred" if wait > 0 else "navy"
            etiket = f"{name}\n({wait}dk)" if wait > 0 else name
            plt.text(
                y, x, etiket, color=renk, fontsize=7,
                ha="center", va="center", fontweight="bold",
            )

        if path:
            # Rota çizgisi ile başlangıç/kasa noktalarını vurgula.
            py, px = zip(*path)
            plt.plot(px, py, color="blue", linewidth=2, alpha=0.7, label="Ajan Rotası")
            plt.scatter(px[0], py[0], color="blue", s=120, zorder=5, label="Başlangıç")
            plt.scatter(px[-1], py[-1], color="green", s=120, zorder=5, label="Kasa")

        legend_patches = [
            mpatches.Patch(facecolor="white", edgecolor="black", label="Yol"),
            mpatches.Patch(facecolor="gray", label="Raf"),
            mpatches.Patch(facecolor="orange", label="Hazırlık Reyonu"),
            mpatches.Patch(facecolor="green", label="Kasa"),
        ]
        plt.legend(handles=legend_patches, loc="upper right", fontsize=8)
        plt.title("Market Yerleşim Planı ve Ajan Rotası")
        plt.grid(True, color="black", alpha=0.2)
        plt.tight_layout()

        if save:
            # Varsayılan çıktı: reports/rota_haritasi.png
            plt.savefig(os.path.join(self.reports_dir, "rota_haritasi.png"), dpi=150)
        if show:
            self._safe_show()
        else:
            plt.close()

    def gantt_ciz(self, event_log, save=True, show=True):
        """Zaman optimizasyonunu gösteren Gantt Şeması."""
        if not event_log:
            print("Gantt için veri yok!")
            return

        fig, ax = plt.subplots(figsize=(14, 5))

        colors = {TASK_WALK: "skyblue", TASK_WAIT: "salmon", TASK_PICK: "lightgreen"}

        for i, event in enumerate(event_log):
            start = event["Start"]
            duration = event["Finish"] - start
            ax.broken_barh(
                [(start, duration)], (10, 9),
                facecolors=colors.get(event["Task"], "gray"),
                edgecolors="black", linewidth=0.3,
            )
            mid_point = start + duration / 2
            rot = 90 if duration < 3 else 0
            ax.text(
                mid_point, 14.5, event["Label"],
                ha="center", va="center", fontsize=7, rotation=rot,
            )

        ax.set_ylim(5, 25)
        ax.set_xlim(0, event_log[-1]["Finish"] + 5)
        ax.set_xlabel("Zaman (Birim)")
        ax.set_yticks([14.5])
        ax.set_yticklabels(["Ajan Aktivitesi"])
        ax.grid(True, axis="x", linestyle="--", alpha=0.5)

        patches = [mpatches.Patch(color=c, label=k) for k, c in colors.items()]
        plt.legend(handles=patches, loc="upper right")
        plt.title("Zaman Yönetimi Analizi (Gantt Şeması)")
        plt.tight_layout()

        if save:
            plt.savefig(os.path.join(self.reports_dir, "gantt_semasi.png"), dpi=150)
        if show:
            self._safe_show()
        else:
            plt.close()