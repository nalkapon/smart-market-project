import heapq
from collections import deque

from constants import RAF


class AStar:
    """A* arama algoritması ile en kısa yol bulma."""

    @staticmethod
    def manhattan_mesafesi(p1, p2):
        """İki nokta arasındaki Manhattan mesafesini hesaplar."""
        return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])

    def yol_bul(self, grid, start, end):
        """A* algoritması kullanarak en kısa yolu bulur."""
        width, height = grid.shape
        open_list = []
        heapq.heappush(open_list, (0, start))
        gelinen_yer = {start: None}
        g_skoru = {start: 0}

        while open_list:
            f, su_anki_dugum = heapq.heappop(open_list)

            if su_anki_dugum == end:
                yol = []
                while su_anki_dugum:
                    yol.append(su_anki_dugum)
                    su_anki_dugum = gelinen_yer[su_anki_dugum]
                return yol[::-1]

            for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
                komsu = (su_anki_dugum[0] + dx, su_anki_dugum[1] + dy)

                if 0 <= komsu[0] < width and 0 <= komsu[1] < height:
                    if grid[komsu] != RAF or komsu == end:
                        yeni_g = g_skoru[su_anki_dugum] + 1
                        if komsu not in g_skoru or yeni_g < g_skoru[komsu]:
                            g_skoru[komsu] = yeni_g
                            f_yeni = yeni_g + self.manhattan_mesafesi(komsu, end)
                            heapq.heappush(open_list, (f_yeni, komsu))
                            gelinen_yer[komsu] = su_anki_dugum
        return None


class BFS:
    """Breadth-First Search ile yol bulma (Ablation: heuristic olmadan)."""

    @staticmethod
    def manhattan_mesafesi(p1, p2):
        return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])

    def yol_bul(self, grid, start, end):
        """BFS ile en kısa yolu bulur (heuristic kullanmaz)."""
        width, height = grid.shape
        kuyruk = deque()
        kuyruk.append(start)
        gelinen_yer = {start: None}

        while kuyruk:
            su_anki_dugum = kuyruk.popleft()

            if su_anki_dugum == end:
                yol = []
                while su_anki_dugum:
                    yol.append(su_anki_dugum)
                    su_anki_dugum = gelinen_yer[su_anki_dugum]
                return yol[::-1]

            for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
                komsu = (su_anki_dugum[0] + dx, su_anki_dugum[1] + dy)

                if 0 <= komsu[0] < width and 0 <= komsu[1] < height:
                    if (grid[komsu] != RAF or komsu == end) and komsu not in gelinen_yer:
                        gelinen_yer[komsu] = su_anki_dugum
                        kuyruk.append(komsu)
        return None