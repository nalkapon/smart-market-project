# main.py

from environment import MarketEnvironment
from optimizer import ShoppingOptimizer
from visualizer import MarketVisualizer


def main():
    """Tek senaryoluk demo çalıştırma akışı."""
    print("=" * 55)
    print("  Akıllı Market Alışverişi Rota ve Zaman Planlayıcısı")
    print("=" * 55)

    # Ortamı kurup ürünleri JSON envanterinden yükle.
    market = MarketEnvironment(20, 20)
    market.harita_tasarimi_yap()
    market.urunleri_jsondan_yukle("products.json")

    shopping_list = [
        "Balık", "Et", "Tavuk", "Sarkuteri",   # wait > 0
        "Süt", "Ekmek", "Elma", "Su", "Makarna", "Pirinç",  # wait = 0
    ]

    # Varsayılan olarak hibrit stratejiyi çalıştır.
    optimizer = ShoppingOptimizer(market)
    final_route, total_time, events, metrics = optimizer.calculate_total_cost(
        (0, 0), shopping_list, strategy="smart"
    )

    print(f"\nAlışveriş Tamamlandı! Toplam Süre: {total_time} birim")
    print(f"  Yürüyüş: {metrics['walk']}  |  Bekleme: {metrics['wait']}  |  Alım/Teslim: {metrics['pick']}")

    # Aynı alışveriş listesi için tüm stratejileri kıyasla.
    karsilastirma = optimizer.compare_strategies((0, 0), shopping_list)
    print("\nStrateji Karşılaştırması:")
    for key, data in karsilastirma.items():
        m = data["metrics"]
        print(
            f"  {key:25s}  Süre: {data['total_time']:4d}  "
            f"(walk:{m['walk']}  wait:{m['wait']}  pick:{m['pick']})"
        )

    ozet = optimizer.smart_karar_ozeti()
    if ozet:
        print("\nSmart Hibrit Karar Günlüğü (bu çalıştırma):")
        for k, v in sorted(ozet.items(), key=lambda x: -x[1]["count"]):
            print(f"  {k:20s}  {v['count']} kez  (%{v['oran']:.1f})")

    viz = MarketVisualizer(market)
    show_figures = False

    # Görseller reports/ klasörüne kaydedilir.
    print("\nGantt Şeması çiziliyor...")
    viz.gantt_ciz(events, show=show_figures)

    print("Rota Haritası çiziliyor...")
    viz.haritayi_goster(path=final_route, show=show_figures)


if __name__ == "__main__":
    main()