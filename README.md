# Akilli Market Alisverisi Rota ve Zaman Planlayicisi

Market icindeki urun toplama rotasini, hazirlik surelerini (Balik, Et, Tavuk, Sarkuteri) dikkate alarak optimize eden akilli ajan.

## Dosya Yapisi

Tum dosyalar ayni klasorde (duz/flat) olmalidir:

```
calisma_klasoru/
├── main.py
├── veri_olustur.py
├── constants.py
├── environment.py
├── optimizer.py
├── pathfinding.py
├── visualizer.py
├── products.json
└── README.md
```

**Onemli:**
- Tum `.py` dosyalari ve `products.json` ayni klasorde olmalidir.
- Komutlar bu klasorden calistirilmalidir.

## 0) Sifirdan Kurulum 

Bu adimlar yeni bir bilgisayarda projeyi ilk kez calistirmak icindir.
### Gereksinimler

- Python 3.10+
- pip
### Projeyi ac
Repo klasorune girin:
```bash
cd market
```

### Sanal ortam olustur ve aktif et

Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### Bagimliliklari kur

```bash
python -m pip install --upgrade pip
python -m pip install numpy matplotlib
```

### Hizli dogrulama

```bash
python main.py
```

Basarili calismada terminalde strateji karsilastirmasi gorulur ve su dosyalar uretilir:

- `reports/gantt_semasi.png`
- `reports/rota_haritasi.png`

## Calistirma

```bash
python main.py
```

## Karsilastirmali Deney 

```bash
python veri_olustur.py --seed 42 --runs 100 --grid-sizes 15x15,20x20,30x30 --product-counts 10,20,35 --wait-ratios 0.2,0.4,0.6
```

Kisa test (hizli kontrol) icin:

```bash
python veri_olustur.py --runs 3
```

### Uretilen dosyalar

| Dosya | Aciklama |
|-------|----------|
| `reports/test_sonuclari.csv` | Senaryo bazli ham sonuclar |
| `reports/ozet_istatistik.csv` | Ortalama, std, %95 CI ozet tablosu |
| `reports/ozet_konfig.csv` | Her konfig icin (grid/urun/wait orani) ozet istatistik |
| `reports/karsilastirma_bar.png` | Ilk N senaryonun bar grafigi |
| `reports/boxplot_dagilim.png` | Strateji sure dagilimi (boxplot) |
| `reports/ablation_analizi.png` | Bilesen etkisi (ablation bar) |
| `reports/gantt_semasi.png` | Zaman yonetimi Gantt semasi |
| `reports/rota_haritasi.png` | Market haritasi ve ajan rotasi |

Not: `--runs` degeri her bir konfig icin calisir. Ornegin 3x3x3=27 konfig ve `--runs 100` icin toplam 2700 senaryo uretilir.

## Sik Karsilasilan Sorunlar

### `ModuleNotFoundError: No module named 'numpy'` veya `'matplotlib'`

Sanal ortam aktif degil veya bagimliliklar kurulmamis olabilir.

```bash
python -m pip install numpy matplotlib
```

### PowerShell'de aktivasyon engeli

Gerekirse bu komutu bir kez calistirin:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Stratejiler

| Strateji | Aciklama |
|----------|----------|
| `naive_list_order` | Liste sirasinda gezer, yerinde bekler |
| `naive_nearest` | En yakin urune gider, yerinde bekler |
| `smart_no_wait` | Ablation: concurrent siparis, wait-priority yok |
| `smart_wait_priority` | Concurrent + bekleme onceligi skoru (d - alpha*w) |
| `smart` | Hibrit adaptif: birden fazla stratejiyi simule edip en dusuk sureliyi secer |

## Yol Bulma

- **A\*** (varsayilan): Manhattan heuristic ile optimal yol
- **BFS** (ablation): Heuristic olmadan karsilastirma icin

## Tekrarlanabilirlik

Tum deneyler `--seed` parametresi ile deterministiktir. Rapor icin en az `--runs 100` onerilir.

## Dosya Gorevleri ve Aciklamalari

Teslim paketine dahil edilen kod dosyalarinin ne is yaptigi asagidadir:

### Ana Calistirilabilir Dosyalar

**`main.py`** - Tek Senaryo Calistirma ve Basit Deney
- Market ortamini 20x20 ızgarada kurar.
- Urun envanterini JSON dosyasindan yukler.
- Smart hibrit stratejisi ile tek bir alisverış listesini cozar.
- Tum stratejileri (naive_list_order, naive_nearest, smart_no_wait, smart_wait_priority, smart) aynı listeye karsılastırarak print eder.
- Ajan karar günlüğünü (decision log) ekranda gösterir.
- Rota haritasi ve Gantt zaman şemasini reports/ klasörüne kaydeder.
- Hızlı test/notlandirma icin idealdir.

**`veri_olustur.py`** - Toplu Deney Üretimi ve Rapor Analizi
- Komut satırı parametrelerini okur: grid-sizes, product-counts, wait-ratios, runs, seed.
- Verilen parametrelerin tum kombinasyonlarinda sistemli deney çalıştırır.
  - Ornek: 3 grid × 3 urun sayısı × 3 wait orani × 100 run = 2700 senaryo
- Her senaryo için 5 stratejinin toplam sürelerini kaydeder.
- Senaryo-bazli ham sonuçları `reports/test_sonuclari.csv` dosyasina kaydeder.
- Global istatistikleri (ortalama, std, %95 güven araligi) `reports/ozet_istatistik.csv` dosyasina kaydetir.
- Konfigürasyon-bazli ozetleri (her konfig icin min/max/mean) `reports/ozet_konfig.csv` dosyasina kaydetir.
- Dört tür görsel olusturur: bar (senaryo karşılaştırması), boxplot, ablation ve ısı haritası.
- Rapor üretimi ve bulguları desteklemek icin kritik dosyadır.

### Kaynak Modulleri (src/)

**`src/constants.py`** - Projede Kullanılan Sabit Tanımları
- Izgara hucre tipleri ve kodlari: YOL=0, RAF=1, HAZIRLIK_REYONU=2, KASA=3
- Görev isimlendirmesi: TASK_WALK (yürüyüş), TASK_WAIT (bekleme), TASK_PICK (alım/teslim)
- Renklendir haritasi (görsel çıktılar için): hücre tipi → RGB renk

**`src/environment.py`** - Market Ortamı Modeli
- 2B ızgara market ortamini numpy dizileri ile temsil eder.
- Raf blokları ekleme (raf_ekle) ve ürün yerleştirme (urun_yerlestir) islemi saglar.
- Varsayılan harita tasarimi: kenar rafları, dikey raf adaları, kasa pozisyonu, örnek ürünler.
- JSON dosyasindan urun envanteri yukleyerek dinamik ortam kurulumunu destekler.
- Ürünün konum ve bekleme süresi bilgisini (wait_time) saklar.

**`src/pathfinding.py`** - Yol Bulma Algoritmalari
- AStar sınıfı: Manhattan heuristic kullanan A* algoritması; ızgara ortaminda en kısa yolu bulur.
- BFS sınıfı: Heuristic olmayan Breadth-First Search; ablation/referans olarak karşılaştırma için.
- Her iki yöntemde raf hücreleri geçilmez engel, başlangıç/hedef hariç.
- Yol varsa (x,y) koordinatlarinin listesini döndürür, yoksa None.

**`src/optimizer.py`** - Strateji Simülasyonu ve Maliyet Hesaplama
- ShoppingOptimizer sınıfı tüm stratejileri kapsar.
- Beş strateji simulatörü:
  1. Naive_list_order: Liste sırasıyla dolaş, hazırlık ürünlerinde yerinde bekle.
  2. Naive_nearest: Her adımda en yakın ürüne git, hazırlık ürünlerinde yerinde bekle.
  3. Smart_no_wait (Ablation): Eşzamanlı sipariş mantığı, bekleme önceliklendirmesi YOK.
  4. Smart_wait_priority: Mesafe ve bekleme süresi birlikte skorla (d - 1.2*w), eşzamanlı sipariş.
  5. Smart (Hibrit): Dört aday stratejiyi simule edip en düşük toplam süreli sonuç seç.
- Toplam maliyet = Yürüyüş Süresi + Bekleme Süresi + Alım/Teslim İşlem Süresi
- Smart Hibrit için karar günlüğü (hangi alt-strateji kazandığı) saklar.

**`src/visualizer.py`** - Görsel Çıktı Üretimi
- MarketVisualizer sınıfı market haritasını ve zaman analiz görselleri üretir.
- haritayi_goster(): Market yerleşimi, ürün konumları ve ajan rotasını çizer.
  - Hazırlık ürünleri (wait_time > 0) kırmızı, normal ürünler lacivert yazılır.
  - Başlangıç/kasa noktaları vurgulanır.
- gantt_ciz(): Zaman çizelgesi; yürüyüş/bekleme/alım işlemlerini renkli çubuklar ile gösterir.
  - Y ekseni = ajan aktivitesi, X ekseni = zaman birimi.
- Tüm görseller PNG formatında reports/ klasörüne kaydedilir (dpi=150).

### Veri ve İnput Dosyaları

**`data/products.json`** - Opsiyonel Ürün Envanteri
- main.py tarafından kullanılır (load gerçekleşir).
- Varsayılan main.py'de hardcoded ürünler var, ama özel envanter için bu dosya gerekli.

## Teslim Kapsami

- Teslimde yalnizca gelistirilen kaynak kod dosyalari yuklenmelidir.
- `reports/` altindaki CSV ve PNG ciktilari, kod calistiginda yeniden olustugu icin zorunlu teslim dosyasi degildir.
- `data/products.json` dosyasi, kodun calismasi icin gerekli girdidir; istenirse teslim paketine dahil edilebilir.

## Dosya Isimlendirme Kurali (Teslim Icin)

- Dosya adlari kisa ve anlamli olmali (ornek: `pathfinding.py`, `optimizer.py`).
- Python dosyalari icin `snake_case` tercih edilmelidir.
- Bosluk ve Turkce karakter iceren dosya adlarindan kacinilmalidir.

## Kod Aciklama Notu

Puanlamayi desteklemek icin cekirdek modullerde kisa aciklayici yorumlar ve docstringler eklenmistir. Ozellikle:

- Ana akis adimlari (`main.py`)
- Ortam kurulum/yukleme adimlari (`src/environment.py`)
- Simulasyon ve maliyet hesap adimlari (`src/optimizer.py`)
- Gorsellestirme adimlari (`src/visualizer.py`)

Bu yaklasim kodun okunabilirligini arttirir ve degerlendirmede teknik anlatimi guclendirir.
