import numpy as np
import json
from constants import YOL, RAF, HAZIRLIK_REYONU, KASA


class MarketEnvironment:
    """Market ızgara yapısını ve ürün konumlarını yöneten ortam sınıfı."""

    def __init__(self, width=20, height=20):
        self.width = width
        self.height = height
        # 2D Izgara Haritası 
        self.grid = np.full((width, height), YOL)
        self.products = {} # Ürün Adı -> (x, y, bekleme_suresi)

    def raf_ekle(self, x_start, y_start, x_end, y_end):
        """Belirtilen koordinat aralığına raf blokları yerleştirir."""
        self.grid[x_start:x_end, y_start:y_end] = RAF

    def urun_yerlestir(self, name, x, y, wait_time=0):
        """Markete ürün ve koordinat ekler. Bekleme süresi varsa hazırlık reyonu olarak işaretler."""
        tipe = HAZIRLIK_REYONU if wait_time > 0 else RAF
        self.grid[x, y] = tipe
        self.products[name] = {"pos": (x, y), "wait_time": wait_time}

    def harita_tasarimi_yap(self):
        """Varsayılan market yerleşimini (raf, kasa, örnek ürünler) oluşturur."""
        # Kenar rafları
        self.raf_ekle(1, 1, 19, 2)
        # Orta raflar (Aralarda yollar olacak şekilde)
        for i in range(4, 17, 4):
            self.raf_ekle(i, 4, i+2, 15)
        
        # Kasa noktası
        self.grid[18, 18] = KASA
        
        self.urun_yerlestir("Balık",     2,  3,  wait_time=25)
        self.urun_yerlestir("Et",        13, 5,  wait_time=20)
        self.urun_yerlestir("Tavuk",     17, 12, wait_time=18)
        self.urun_yerlestir("Sarkuteri", 3,  16, wait_time=12)
        self.urun_yerlestir("Süt",       2,  10)
        self.urun_yerlestir("Ekmek",     18, 2)
        self.urun_yerlestir("Elma",      1,  15)
        self.urun_yerlestir("Peynir",    6,  15)
        self.urun_yerlestir("Yoğurt",    10, 15)
        self.urun_yerlestir("Su",        18, 10)
        self.urun_yerlestir("Meyve Suyu",14, 15)
        self.urun_yerlestir("Makarna",   9,  3)
        self.urun_yerlestir("Pirinç",    15, 16)
        self.urun_yerlestir("Domates",   7,  10)

    def urunleri_jsondan_yukle(self, json_path, clear_existing=False):
        """Ürün envanterini JSON dosyasından okuyup ortama yerleştirir."""

        if clear_existing:
            # İstenirse önce mevcut ürün işaretlerini temizle.
            self.products = {}
            self.grid[self.grid == HAZIRLIK_REYONU] = YOL

        with open(json_path, mode="r", encoding="utf-8") as file:
            data = json.load(file)

        for item in data.get("inventory", []):
            name = item["name"]
            x = int(item["x"])
            y = int(item["y"])
            wait_time = int(item.get("wait_time", 0))
            self.urun_yerlestir(name, x, y, wait_time=wait_time)