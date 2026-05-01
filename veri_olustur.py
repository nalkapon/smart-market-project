"""Toplu deney üretimi ve rapor çıktısı oluşturma scripti.

Bu dosya farklı konfigürasyonlarda çoklu senaryo üretir, stratejileri karşılaştırır
ve CSV/PNG çıktıları reports/ klasörüne kaydeder.
"""

import argparse
import csv
import math
import os
import random
from statistics import mean, pstdev

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from constants import KASA, RAF
from environment import MarketEnvironment
from optimizer import ShoppingOptimizer


STRATEGIES = [
    ("naive_list_order", "Naive (Liste Sırası)"),
    ("naive_nearest", "Naive (En Yakın)"),
    ("smart_no_wait", "Ablation (Concurrent, önceliksiz)"),
    ("smart_wait_priority", "Wait-Priority (Concurrent+Öncelik)"),
    ("smart", "Smart Hibrit (En İyi Seçim)"),
]

WAIT_NAME_POOL = [
    "Balık", "Et", "Tavuk", "Sarkuteri", "Kasap", "Deniz Ürünü", "Marine",
]
NORMAL_NAME_POOL = [
    "Süt", "Ekmek", "Elma", "Peynir", "Yoğurt", "Su", "Meyve Suyu",
    "Makarna", "Pirinç", "Domates", "Patates", "Soğan", "Zeytin",
    "Reçel", "Bisküvi", "Çay", "Kahve", "Un", "Yağ", "Tuz", "Şeker",
]
WAIT_TIMES = [8, 10, 12, 15, 18, 20, 25]


def guven_araligi_95(values):
    """Normal yaklaşım ile %95 güven aralığı yarıçapını döndürür."""
    if not values:
        return 0.0
    sigma = pstdev(values) if len(values) > 1 else 0.0
    return 1.96 * (sigma / math.sqrt(len(values)))


def iyilesme_yuzdesi(baseline, optimized):
    if baseline == 0:
        return 0.0
    return ((baseline - optimized) / baseline) * 100


def _parse_int_list(raw, default):
    if not raw:
        return default
    return [int(part.strip()) for part in raw.split(",") if part.strip()]


def _parse_float_list(raw, default):
    if not raw:
        return default
    return [float(part.strip()) for part in raw.split(",") if part.strip()]


def _parse_grid_sizes(raw, default):
    """CLI'dan gelen 15x15,20x20 formatındaki metni tuple listesine çevirir."""
    if not raw:
        return default

    result = []
    for token in raw.split(","):
        token = token.strip().lower()
        if not token:
            continue
        if "x" not in token:
            raise ValueError(f"Geçersiz grid formatı: {token}. Örnek: 20x20")
        w_str, h_str = token.split("x", 1)
        width = int(w_str)
        height = int(h_str)
        result.append((width, height))
    return result


def _harita_kur(width, height):
    """Deneyler için parametrik market haritası oluşturur."""
    market = MarketEnvironment(width, height)

    # Üst koridor rafı
    if width >= 4 and height >= 3:
        market.raf_ekle(1, 1, width - 1, 2)

    # Dikey raf adaları
    if width >= 8 and height >= 8:
        y_start = 3
        y_end = max(y_start + 1, height - 3)
        for x in range(3, width - 2, 4):
            market.raf_ekle(x, y_start, min(x + 2, width - 1), y_end)

    # Kasa
    kasa_pos = (max(1, width - 2), max(1, height - 2))
    market.grid[kasa_pos] = KASA
    market.products = {}
    return market, kasa_pos


def _urunleri_uret_ve_yerlestir(market, product_count, wait_ratio, rng, start_pos, kasa_pos):
    """Rastgele ürün isim/konum üretip bekleme süreleriyle birlikte yerleştirir."""
    product_count = max(3, product_count)
    wait_ratio = min(0.9, max(0.0, wait_ratio))
    wait_count = max(1, round(product_count * wait_ratio))
    wait_count = min(wait_count, product_count)

    shelf_cells = [
        (x, y)
        for x in range(market.width)
        for y in range(market.height)
        if market.grid[x, y] == RAF and (x, y) not in (start_pos, kasa_pos)
    ]
    walk_cells = [
        (x, y)
        for x in range(market.width)
        for y in range(market.height)
        if market.grid[x, y] != KASA and (x, y) not in (start_pos, kasa_pos)
    ]

    candidates = shelf_cells if len(shelf_cells) >= product_count else walk_cells
    if len(candidates) < product_count:
        raise ValueError(
            f"Yeterli hücre yok. Grid={market.width}x{market.height}, ürün={product_count}"
        )

    selected_cells = rng.sample(candidates, product_count)

    products = []
    for idx, (x, y) in enumerate(selected_cells):
        is_wait = idx < wait_count
        if is_wait:
            base = WAIT_NAME_POOL[idx % len(WAIT_NAME_POOL)]
            wait_time = rng.choice(WAIT_TIMES)
            name = f"{base}_{idx + 1}"
        else:
            normal_idx = idx - wait_count
            base = NORMAL_NAME_POOL[normal_idx % len(NORMAL_NAME_POOL)]
            wait_time = 0
            name = f"{base}_{normal_idx + 1}"

        market.urun_yerlestir(name, x, y, wait_time=wait_time)
        products.append(name)

    rng.shuffle(products)
    return products


def _bar_chart_ciz(all_results, ilk_n=25):
    """İlk N senaryoda strateji sürelerini çubuk grafik olarak kaydeder."""
    n = min(ilk_n, len(next(iter(all_results.values()))))
    if n <= 0:
        return

    x = np.arange(n)
    bar_count = len(STRATEGIES)
    width = 0.8 / bar_count
    colors = ["gray", "silver", "orange", "steelblue", "royalblue"]

    plt.figure(figsize=(14, 6))
    for idx, (key, label) in enumerate(STRATEGIES):
        vals = all_results[key][:n]
        plt.bar(x + idx * width, vals, width, label=label, color=colors[idx])

    plt.xlabel("Senaryo No")
    plt.ylabel("Toplam Süre (Birim)")
    plt.title(f"İlk {n} Senaryoda Strateji Karşılaştırması")
    plt.xticks(x + width * (bar_count - 1) / 2, [str(i + 1) for i in range(n)])
    plt.legend()
    plt.grid(axis="y", linestyle="--", alpha=0.5)
    plt.tight_layout()
    plt.savefig("reports/karsilastirma_bar.png", dpi=150)
    plt.close()


def _boxplot_ciz(all_results):
    """Strateji süre dağılımlarını boxplot olarak kaydeder."""
    data = [all_results[key] for key, _ in STRATEGIES]
    if not data or not data[0]:
        return

    labels = [
        label
        .replace("(Concurrent, önceliksiz)", "(Concurrent,\nönceliksiz)")
        .replace("(Concurrent+Öncelik)", "(Concurrent+\nÖncelik)")
        for _, label in STRATEGIES
    ]
    colors = ["lightgray", "silver", "moccasin", "lightsteelblue", "cornflowerblue"]

    fig, ax = plt.subplots(figsize=(11, 6))
    bp = ax.boxplot(data, patch_artist=True, tick_labels=labels)
    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)

    plt.setp(ax.get_xticklabels(), rotation=12, ha="right")

    ax.set_ylabel("Toplam Süre (Birim)")
    ax.set_title("Strateji Süre Dağılımları (Box Plot)")
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    fig.subplots_adjust(bottom=0.23)
    plt.tight_layout()
    plt.savefig("reports/boxplot_dagilim.png", dpi=150)
    plt.close()


def _ablation_bar_ciz(all_results):
    """Stratejilerin ortalama sürelerini karşılaştıran ablation grafiği üretir."""
    if not all_results["smart"]:
        return

    means = {key: mean(all_results[key]) for key, _ in STRATEGIES}
    labels = [
        label
        .replace("(Concurrent, önceliksiz)", "(Concurrent,\nönceliksiz)")
        .replace("(Concurrent+Öncelik)", "(Concurrent+\nÖncelik)")
        for _, label in STRATEGIES
    ]
    vals = [means[key] for key, _ in STRATEGIES]
    colors = ["gray", "silver", "orange", "steelblue", "royalblue"]

    plt.figure(figsize=(11, 5.5))
    bars = plt.bar(labels, vals, color=colors, edgecolor="black", linewidth=0.5)
    plt.xticks(rotation=12, ha="right")
    for bar, value in zip(bars, vals):
        plt.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1,
            f"{value:.1f}",
            ha="center",
            va="bottom",
            fontsize=10,
        )

    plt.ylabel("Ortalama Toplam Süre (Birim)")
    plt.title("Ablation Analizi: Bileşen Etkisi")
    plt.grid(axis="y", linestyle="--", alpha=0.5)
    plt.gcf().subplots_adjust(bottom=0.23)
    plt.tight_layout()
    plt.savefig("reports/ablation_analizi.png", dpi=150)
    plt.close()


def _konfig_isi_haritasi_ciz(config_results, grid_sizes, product_counts, wait_ratios):
    """Her grid boyutu için: wait_ratio × ürün_sayısı ısı haritası.
    Renk = Smart'ın Naive Nearest'e göre iyileşme yüzdesi.
    IEEE raporundaki 'parametre duyarlılık analizi' için uygundur.
    """
    n_grids = len(grid_sizes)
    if n_grids == 0:
        return

    fig, axes = plt.subplots(1, n_grids, figsize=(5 * n_grids, 4), squeeze=False)

    for col, (width, height) in enumerate(grid_sizes):
        ax = axes[0][col]
        matrix = []
        for pc in product_counts:
            row = []
            for wr in wait_ratios:
                key = (width, height, pc, wr)
                if key not in config_results:
                    row.append(float("nan"))
                    continue
                smart_vals = config_results[key]["smart"]
                nearest_vals = config_results[key]["naive_nearest"]
                if not smart_vals or not nearest_vals:
                    row.append(float("nan"))
                    continue
                impr = mean(
                    iyilesme_yuzdesi(n, s)
                    for n, s in zip(nearest_vals, smart_vals)
                )
                row.append(round(impr, 2))
            matrix.append(row)

        data = np.array(matrix, dtype=float)
        im = ax.imshow(data, cmap="RdYlGn", aspect="auto", vmin=0)
        ax.set_xticks(range(len(wait_ratios)))
        ax.set_xticklabels([f"{wr:.1f}" for wr in wait_ratios], fontsize=9)
        ax.set_yticks(range(len(product_counts)))
        ax.set_yticklabels([str(pc) for pc in product_counts], fontsize=9)
        ax.set_xlabel("Wait Oranı", fontsize=9)
        ax.set_ylabel("Ürün Sayısı", fontsize=9)
        ax.set_title(f"Grid {width}×{height}", fontsize=10)

        for i in range(len(product_counts)):
            for j in range(len(wait_ratios)):
                val = data[i, j]
                if not np.isnan(val):
                    ax.text(j, i, f"%{val:.1f}", ha="center", va="center",
                            fontsize=8, color="black", fontweight="bold")

        plt.colorbar(im, ax=ax, label="İyileşme (%)")

    fig.suptitle(
        "Smart Hibrit vs Naive En Yakın — Parametre Duyarlılık Analizi\n"
        "(Renk: Smart'ın iyileşme yüzdesi, yeşil = daha iyi)",
        fontsize=11,
    )
    plt.tight_layout()
    plt.savefig("reports/konfig_isi_haritasi.png", dpi=150)
    plt.close()


def _wait_orani_cizgi_grafigi_ciz(config_results, grid_sizes, product_counts, wait_ratios):
    """Wait oranına göre strateji ortalama sürelerini gösteren çizgi grafiği.
    Her satır bir (grid, ürün_sayısı) kombinasyonu; x ekseni wait_ratio.
    """
    # En büyük grid + en yüksek ürün sayısı kombinasyonunu seç (en temsili)
    target_grid = max(grid_sizes, key=lambda g: g[0] * g[1])
    target_pc = max(product_counts)

    smart_means, nn_means, ablation_means, wp_means = [], [], [], []
    for wr in wait_ratios:
        key = (*target_grid, target_pc, wr)
        if key not in config_results:
            smart_means.append(float("nan"))
            nn_means.append(float("nan"))
            ablation_means.append(float("nan"))
            wp_means.append(float("nan"))
            continue
        cfg = config_results[key]
        smart_means.append(mean(cfg["smart"]))
        nn_means.append(mean(cfg["naive_nearest"]))
        ablation_means.append(mean(cfg["smart_no_wait"]))
        wp_means.append(mean(cfg["smart_wait_priority"]))

    wr_labels = [f"{wr:.1f}" for wr in wait_ratios]
    x = range(len(wait_ratios))

    plt.figure(figsize=(8, 5))
    plt.plot(x, nn_means,        "s--", color="silver",      label="Naive (En Yakın)",          linewidth=2)
    plt.plot(x, ablation_means,  "^--", color="orange",      label="Ablation (Concurrent)",    linewidth=2)
    plt.plot(x, wp_means,        "D--", color="steelblue",   label="Wait-Priority",             linewidth=2)
    plt.plot(x, smart_means,     "o-",  color="royalblue",   label="Smart Hibrit",              linewidth=2.5, markersize=8)

    plt.xticks(list(x), wr_labels)
    plt.xlabel("Bekleme Ürünü Oranı (wait_ratio)", fontsize=11)
    plt.ylabel("Ortalama Toplam Süre (Birim)", fontsize=11)
    plt.title(
        f"Wait Oranı Etkisi — Grid {target_grid[0]}×{target_grid[1]}, {target_pc} Ürün",
        fontsize=11,
    )
    plt.legend(fontsize=9)
    plt.grid(axis="y", linestyle="--", alpha=0.5)
    plt.tight_layout()
    plt.savefig("reports/wait_orani_etkisi.png", dpi=150)
    plt.close()


def rapor_olustur(seed=42, runs=100, grid_sizes=None, product_counts=None, wait_ratios=None):
    os.makedirs("reports", exist_ok=True)

    rng = random.Random(seed)
    start_pos = (0, 0)

    grid_sizes = grid_sizes or [(20, 20)]
    product_counts = product_counts or [14]
    wait_ratios = wait_ratios or [0.3]

    configs = []
    for width, height in grid_sizes:
        for product_count in product_counts:
            for wait_ratio in wait_ratios:
                configs.append((width, height, product_count, wait_ratio))

    all_results = {key: [] for key, _ in STRATEGIES}
    config_results = {
        (w, h, p, wr): {key: [] for key, _ in STRATEGIES}
        for (w, h, p, wr) in configs
    }
    # Hibrit Smart karar günlüğü: hangi alt-strateji kaç kez kazandı
    decision_log = {"wait_priority": 0, "smart_no_wait": 0, "naive_nearest": 0, "naive_list_order": 0}

    detail_path = "reports/test_sonuclari.csv"
    summary_path = "reports/ozet_istatistik.csv"
    summary_config_path = "reports/ozet_konfig.csv"

    total_scenarios = len(configs) * runs
    done = 0

    print(
        f"Testler çalıştırılıyor (seed={seed}, konfig={len(configs)}, toplam senaryo={total_scenarios})..."
    )

    with open(detail_path, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        header = [
            "Konfig",
            "Grid",
            "Urun Hedef",
            "Wait Orani",
            "Senaryo No",
            "Urun Sayisi",
            "Liste Icerigi",
        ]
        for _, label in STRATEGIES:
            header.append(f"{label} (Birim)")
        header.append("Smart Iyilesme vs Naive Liste (%)")
        header.append("Smart Iyilesme vs Naive En Yakin (%)")
        header.append("Smart Kazanan Alt-Strateji")
        writer.writerow(header)

        for config_idx, (width, height, product_count, wait_ratio) in enumerate(configs, start=1):
            config_id = f"C{config_idx:02d}"
            config_key = (width, height, product_count, wait_ratio)

            for scenario_no in range(1, runs + 1):
                market, kasa_pos = _harita_kur(width, height)
                all_products = _urunleri_uret_ve_yerlestir(
                    market,
                    product_count,
                    wait_ratio,
                    rng,
                    start_pos,
                    kasa_pos,
                )

                sample_size = rng.randint(3, len(all_products))
                shopping_list = rng.sample(all_products, sample_size)

                optimizer = ShoppingOptimizer(market)
                times = {}
                for key, _ in STRATEGIES:
                    _, total_time, _, _ = optimizer.calculate_total_cost(
                        start_pos=start_pos,
                        shopping_list=shopping_list,
                        strategy=key,
                        kasa_pos=kasa_pos,
                    )
                    times[key] = total_time
                    all_results[key].append(total_time)
                    config_results[config_key][key].append(total_time)

                improve_vs_list = iyilesme_yuzdesi(times["naive_list_order"], times["smart"])
                improve_vs_nearest = iyilesme_yuzdesi(times["naive_nearest"], times["smart"])

                # Karar günlüğü: Smart'ta hangi alt-strateji kazandı?
                winner = optimizer._last_smart_winner
                if winner and winner in decision_log:
                    decision_log[winner] += 1

                writer.writerow([
                    config_id,
                    f"{width}x{height}",
                    product_count,
                    f"{wait_ratio:.2f}",
                    scenario_no,
                    sample_size,
                    ", ".join(shopping_list),
                    times["naive_list_order"],
                    times["naive_nearest"],
                    times["smart_no_wait"],
                    times["smart_wait_priority"],
                    times["smart"],
                    f"{improve_vs_list:.2f}",
                    f"{improve_vs_nearest:.2f}",
                    winner or "",
                ])

                done += 1
                if done % 50 == 0 or done == total_scenarios:
                    print(f"  {done}/{total_scenarios} senaryo tamamlandı...")

    with open(summary_path, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Metod", "Ortalama", "Std", "95% CI (±)", "Min", "Max"])
        for key, label in STRATEGIES:
            values = all_results[key]
            writer.writerow([
                label,
                f"{mean(values):.2f}",
                f"{pstdev(values):.2f}",
                f"{guven_araligi_95(values):.2f}",
                f"{min(values)}",
                f"{max(values)}",
            ])

    with open(summary_config_path, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([
            "Grid",
            "Urun Hedef",
            "Wait Orani",
            "Metod",
            "Ortalama",
            "Std",
            "95% CI (±)",
        ])
        for width, height, product_count, wait_ratio in configs:
            cfg = config_results[(width, height, product_count, wait_ratio)]
            for key, label in STRATEGIES:
                values = cfg[key]
                writer.writerow([
                    f"{width}x{height}",
                    product_count,
                    f"{wait_ratio:.2f}",
                    label,
                    f"{mean(values):.2f}",
                    f"{pstdev(values):.2f}",
                    f"{guven_araligi_95(values):.2f}",
                ])

    print("Grafikler oluşturuluyor...")
    _bar_chart_ciz(all_results)
    _boxplot_ciz(all_results)
    _ablation_bar_ciz(all_results)
    _konfig_isi_haritasi_ciz(config_results, grid_sizes, product_counts, wait_ratios)
    _wait_orani_cizgi_grafigi_ciz(config_results, grid_sizes, product_counts, wait_ratios)

    smart_vs_list = mean(
        iyilesme_yuzdesi(n, s)
        for n, s in zip(all_results["naive_list_order"], all_results["smart"])
    )
    smart_vs_nearest = mean(
        iyilesme_yuzdesi(n, s)
        for n, s in zip(all_results["naive_nearest"], all_results["smart"])
    )
    smart_vs_ablation = mean(
        iyilesme_yuzdesi(n, s)
        for n, s in zip(all_results["smart_no_wait"], all_results["smart"])
    )
    smart_vs_wpabl = mean(
        iyilesme_yuzdesi(n, s)
        for n, s in zip(all_results["smart_wait_priority"], all_results["smart"])
    )

    print("\n" + "=" * 60)
    print(f"  SONUÇ ÖZETİ (Seed: {seed}, Konfig: {len(configs)}, Senaryo: {total_scenarios})")
    print("=" * 60)
    for key, label in STRATEGIES:
        values = all_results[key]
        print(f"  {label:42s}  Ort: {mean(values):7.2f}  Std: {pstdev(values):5.2f}")

    print(f"\n  Smart iyileşme (vs Naive Liste):         %{smart_vs_list:.2f}")
    print(f"  Smart iyileşme (vs Naive En Yakın):      %{smart_vs_nearest:.2f}")
    print(f"  Smart iyileşme (vs Ablation Concurrent): %{smart_vs_ablation:.2f}")
    print(f"  Smart iyileşme (vs Wait-Priority Temel): %{smart_vs_wpabl:.2f}")
    print("="*60)

    # Karar Günlüğü Özeti
    total_decisions = sum(decision_log.values())
    if total_decisions > 0:
        print("\n  KARAR GÜNLÜĞÜ: Smart Hibrit Alt-Strateji Seçimleri")
        print("  " + "-" * 45)
        name_map = {
            "wait_priority": "Wait-Priority",
            "smart_no_wait": "Concurrent (önceliksiz)",
            "naive_nearest": "Naive En Yakın",
            "naive_list_order": "Naive Liste",
        }
        printed_labels = set()
        for k, v in sorted(decision_log.items(), key=lambda x: -x[1]):
            display_name = name_map.get(k, k)
            if display_name in printed_labels:
                continue
            printed_labels.add(display_name)
            pct = v / total_decisions * 100
            print(f"  {display_name:30s}  {v:5d} kez  (%{pct:.1f})")
    print("="*60)

    print("\nÇıktılar:")
    print(f"  Detay CSV:         {detail_path}")
    print(f"  Özet CSV:          {summary_path}")
    print(f"  Konfig Özet:       {summary_config_path}")
    print("  Grafikler:")
    print("    reports/karsilastirma_bar.png")
    print("    reports/boxplot_dagilim.png")
    print("    reports/ablation_analizi.png")
    print("    reports/konfig_isi_haritasi.png   ← YENİ (ısı haritası)")
    print("    reports/wait_orani_etkisi.png     ← YENİ (çizgi grafik)")


def main():
    parser = argparse.ArgumentParser(description="Market çoklu-konfigürasyon performans raporu üretir.")
    parser.add_argument("--seed", type=int, default=42, help="Rastgelelik tohumu")
    parser.add_argument("--runs", type=int, default=100, help="Her konfigürasyon için senaryo sayısı")
    parser.add_argument(
        "--grid-sizes",
        type=str,
        default="20x20",
        help="Virgülle ayrılmış grid listesi (örn: 15x15,20x20,30x30)",
    )
    parser.add_argument(
        "--product-counts",
        type=str,
        default="14",
        help="Virgülle ayrılmış ürün sayıları (örn: 10,20,35)",
    )
    parser.add_argument(
        "--wait-ratios",
        type=str,
        default="0.3",
        help="Virgülle ayrılmış hazırlık oranları (örn: 0.2,0.4,0.6)",
    )
    args = parser.parse_args()

    grid_sizes = _parse_grid_sizes(args.grid_sizes, default=[(20, 20)])
    product_counts = _parse_int_list(args.product_counts, default=[14])
    wait_ratios = _parse_float_list(args.wait_ratios, default=[0.3])

    try:
        rapor_olustur(
            seed=args.seed,
            runs=args.runs,
            grid_sizes=grid_sizes,
            product_counts=product_counts,
            wait_ratios=wait_ratios,
        )
    except KeyboardInterrupt:
        print("\nCalisma kullanici tarafindan durduruldu (KeyboardInterrupt).")
        print("Isterseniz hizli test icin: python veri_olustur.py --runs 3")


if __name__ == "__main__":
    main()
