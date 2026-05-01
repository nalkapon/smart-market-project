from constants import TASK_PICK, TASK_WAIT, TASK_WALK
from pathfinding import AStar, BFS


class ShoppingOptimizer:
    """Alışveriş stratejilerini simüle eden ve toplam maliyeti hesaplayan sınıf."""

    def __init__(self, market_env, pathfinder="astar"):
        self.market = market_env
        if pathfinder == "bfs":
            self.solver = BFS()
        else:
            self.solver = AStar()
        self.pathfinder_name = pathfinder
        # Hibrit Smart için karar günlüğü: hangi alt-strateji kaç kez kazandı
        self.smart_win_counts = {
            "wait_priority": 0,
            "smart_no_wait": 0,
            "naive_nearest": 0,
            "naive_list_order": 0,
        }
        self._last_smart_winner = None

    @staticmethod
    def _empty_metrics():
        return {"walk": 0, "wait": 0, "pick": 0}

    def _path_distance(self, start_pos, end_pos, distance_cache):
        """İki konum arası yol uzunluğunu hesaplar ve cache'e yazar."""
        if start_pos == end_pos:
            return 0

        key = (start_pos, end_pos)
        rev_key = (end_pos, start_pos)
        if key in distance_cache:
            return distance_cache[key]
        if rev_key in distance_cache:
            return distance_cache[rev_key]

        path = self.solver.yol_bul(self.market.grid, start_pos, end_pos)
        if not path:
            dist = float("inf")
        else:
            dist = len(path) - 1
        distance_cache[key] = dist
        return dist

    def _go_to_target(self, current_pos, target_pos, label, current_time, full_route, event_log, metrics):
        """Ajanı hedefe yürütür, rota ve yürüyüş metriklerini günceller."""
        path = self.solver.yol_bul(self.market.grid, current_pos, target_pos)
        if not path:
            return current_pos, current_time

        travel_time = len(path) - 1
        if travel_time > 0:
            event_log.append(
                {
                    "Task": TASK_WALK,
                    "Start": current_time,
                    "Finish": current_time + travel_time,
                    "Label": label,
                }
            )
            metrics["walk"] += travel_time

        current_time += travel_time
        full_route.extend(path[1:])
        return target_pos, current_time

    def _log_pick(self, label, current_time, event_log, metrics, process_time=1):
        """Alım/sipariş/teslim işlemini zaman çizelgesine ekler."""
        event_log.append(
            {
                "Task": TASK_PICK,
                "Start": current_time,
                "Finish": current_time + process_time,
                "Label": label,
            }
        )
        metrics["pick"] += process_time
        return current_time + process_time

    def _log_wait(self, label, current_time, wait_duration, event_log, metrics):
        """Bekleme süresini zaman çizelgesine ekler."""
        if wait_duration <= 0:
            return current_time
        event_log.append(
            {
                "Task": TASK_WAIT,
                "Start": current_time,
                "Finish": current_time + wait_duration,
                "Label": label,
            }
        )
        metrics["wait"] += wait_duration
        return current_time + wait_duration

    def _finalize_to_checkout(self, current_pos, current_time, full_route, event_log, metrics, kasa_pos):
        """Senaryoyu kasaya dönüşle tamamlar."""
        checkout_label = "Kasa"
        current_pos, current_time = self._go_to_target(
            current_pos,
            kasa_pos,
            checkout_label,
            current_time,
            full_route,
            event_log,
            metrics,
        )
        return full_route, current_time, event_log, metrics

    def _simulate_smart_wait_priority(self, start_pos, valid_items, kasa_pos):
        """Wait-priority stratejisi: mesafe ve bekleme süresini birlikte skorlar."""
        WAIT_WEIGHT = 1.2

        remaining_items = list(valid_items)
        current_pos = start_pos
        current_time = 0
        full_route = [start_pos]
        active_orders = {}  # item -> ready_at_time
        event_log = []
        metrics = self._empty_metrics()
        distance_cache = {}

        while remaining_items or active_orders:
            best_item = None
            is_order_pickup = False

            ready_orders = [
                item for item, ready_at in active_orders.items()
                if current_time >= ready_at
            ]
            if ready_orders:
                best_item = min(
                    ready_orders,
                    key=lambda x: self._path_distance(
                        current_pos, self.market.products[x]["pos"], distance_cache
                    ),
                )
                is_order_pickup = True
            elif remaining_items:
                def _wp_score(item, _pos=current_pos, _cache=distance_cache):
                    d = self._path_distance(_pos, self.market.products[item]["pos"], _cache)
                    wt = self.market.products[item]["wait_time"]
                    return d - WAIT_WEIGHT * wt

                best_item = min(remaining_items, key=_wp_score)

            if not best_item:
                if active_orders:
                    next_ready_time = min(active_orders.values())
                    wait_duration = next_ready_time - current_time
                    current_time = self._log_wait(
                        "Hazırlık Bekleme", current_time, wait_duration,
                        event_log, metrics,
                    )
                    continue
                break

            product = self.market.products[best_item]
            current_pos, current_time = self._go_to_target(
                current_pos, product["pos"], f"-> {best_item}",
                current_time, full_route, event_log, metrics,
            )

            if is_order_pickup:
                current_time = self._log_pick(
                    f"Teslim: {best_item}", current_time, event_log, metrics
                )
                del active_orders[best_item]
            else:
                wait_req = product["wait_time"]
                if wait_req > 0:
                    current_time = self._log_pick(
                        f"Sipariş: {best_item}", current_time, event_log, metrics
                    )
                    active_orders[best_item] = current_time + wait_req
                else:
                    current_time = self._log_pick(
                        f"Alım: {best_item}", current_time, event_log, metrics
                    )
                remaining_items.remove(best_item)

        return self._finalize_to_checkout(
            current_pos, current_time, full_route, event_log, metrics, kasa_pos
        )

    def _simulate_smart(self, start_pos, valid_items, kasa_pos):
        """Aday stratejileri simüle edip en düşük süreli sonucu seçer."""
        candidates = {
            "wait_priority": self._simulate_smart_wait_priority(start_pos, valid_items, kasa_pos),
            "smart_no_wait": self._simulate_smart_no_wait(start_pos, valid_items, kasa_pos),
            "naive_nearest": self._simulate_naive_nearest(start_pos, valid_items, kasa_pos),
            "naive_list_order": self._simulate_naive_list_order(start_pos, valid_items, kasa_pos),
        }
        best_key = min(candidates, key=lambda k: candidates[k][1])
        self._last_smart_winner = best_key
        self.smart_win_counts[best_key] = self.smart_win_counts.get(best_key, 0) + 1
        return candidates[best_key]

    def _simulate_naive_list_order(self, start_pos, valid_items, kasa_pos):
        current_pos = start_pos
        current_time = 0
        full_route = [start_pos]
        event_log = []
        metrics = self._empty_metrics()

        for item in valid_items:
            product = self.market.products[item]
            current_pos, current_time = self._go_to_target(
                current_pos,
                product["pos"],
                f"-> {item}",
                current_time,
                full_route,
                event_log,
                metrics,
            )

            wait_req = product["wait_time"]
            if wait_req > 0:
                current_time = self._log_pick(
                    f"Sipariş: {item}",
                    current_time,
                    event_log,
                    metrics,
                )
                current_time = self._log_wait(
                    f"Bekleme: {item}",
                    current_time,
                    wait_req,
                    event_log,
                    metrics,
                )
                current_time = self._log_pick(
                    f"Teslim: {item}",
                    current_time,
                    event_log,
                    metrics,
                )
            else:
                current_time = self._log_pick(
                    f"Alım: {item}",
                    current_time,
                    event_log,
                    metrics,
                )

        return self._finalize_to_checkout(
            current_pos, current_time, full_route, event_log, metrics, kasa_pos
        )

    def _simulate_naive_nearest(self, start_pos, valid_items, kasa_pos):
      
        remaining_items = valid_items.copy()
        current_pos = start_pos
        current_time = 0
        full_route = [start_pos]
        event_log = []
        metrics = self._empty_metrics()
        distance_cache = {}

        while remaining_items:
            item = min(
                remaining_items,
                key=lambda x: self._path_distance(
                    current_pos,
                    self.market.products[x]["pos"],
                    distance_cache,
                ),
            )
            product = self.market.products[item]

            current_pos, current_time = self._go_to_target(
                current_pos, product["pos"], f"-> {item}",
                current_time, full_route, event_log, metrics,
            )

            wait_req = product["wait_time"]
            if wait_req > 0:
                # Sipariş ver, yerinde bekle, teslim al (sıralı)
                current_time = self._log_pick(
                    f"Sipariş: {item}", current_time, event_log, metrics,
                )
                current_time = self._log_wait(
                    f"Bekleme: {item}", current_time, wait_req,
                    event_log, metrics,
                )
                current_time = self._log_pick(
                    f"Teslim: {item}", current_time, event_log, metrics,
                )
            else:
                current_time = self._log_pick(
                    f"Alım: {item}", current_time, event_log, metrics,
                )

            remaining_items.remove(item)

        return self._finalize_to_checkout(
            current_pos, current_time, full_route, event_log, metrics, kasa_pos
        )

    def _simulate_smart_no_wait(self, start_pos, valid_items, kasa_pos):
      
        remaining_items = valid_items.copy()
        current_pos = start_pos
        current_time = 0
        full_route = [start_pos]
        active_orders = {}
        event_log = []
        metrics = self._empty_metrics()
        distance_cache = {}

        while remaining_items or active_orders:
            best_item = None
            is_order_pickup = False

            # Hazır siparişler
            ready_orders = [item for item, ready_at in active_orders.items() if current_time >= ready_at]
            if ready_orders:
                best_item = min(
                    ready_orders,
                    key=lambda x: self._path_distance(
                        current_pos,
                        self.market.products[x]["pos"],
                        distance_cache,
                    ),
                )
                is_order_pickup = True
            elif remaining_items:
                # Sadece mesafe bazlı seçim (wait bonus yok)
                best_item = min(
                    remaining_items,
                    key=lambda x: self._path_distance(
                        current_pos,
                        self.market.products[x]["pos"],
                        distance_cache,
                    ),
                )

            if not best_item:
                if active_orders:
                    next_ready_time = min(active_orders.values())
                    wait_duration = next_ready_time - current_time
                    current_time = self._log_wait(
                        "Hazırlık Bekleme", current_time, wait_duration, event_log, metrics,
                    )
                    continue
                break

            product = self.market.products[best_item]
            current_pos, current_time = self._go_to_target(
                current_pos, product["pos"], f"-> {best_item}",
                current_time, full_route, event_log, metrics,
            )

            if is_order_pickup:
                current_time = self._log_pick(f"Teslim: {best_item}", current_time, event_log, metrics)
                del active_orders[best_item]
            else:
                wait_req = product["wait_time"]
                if wait_req > 0:
                    current_time = self._log_pick(f"Sipariş: {best_item}", current_time, event_log, metrics)
                    active_orders[best_item] = current_time + wait_req
                else:
                    current_time = self._log_pick(f"Alım: {best_item}", current_time, event_log, metrics)
                remaining_items.remove(best_item)

        return self._finalize_to_checkout(current_pos, current_time, full_route, event_log, metrics, kasa_pos)

    def calculate_total_cost(self, start_pos, shopping_list, strategy="smart", kasa_pos=(18, 18)):

        valid_items = [item for item in shopping_list if item in self.market.products]

        if strategy == "smart":
            return self._simulate_smart(start_pos, valid_items, kasa_pos)
        if strategy == "smart_wait_priority":
            return self._simulate_smart_wait_priority(start_pos, valid_items, kasa_pos)
        if strategy == "smart_no_wait":
            return self._simulate_smart_no_wait(start_pos, valid_items, kasa_pos)
        if strategy == "naive_list_order":
            return self._simulate_naive_list_order(start_pos, valid_items, kasa_pos)
        if strategy == "naive_nearest":
            return self._simulate_naive_nearest(start_pos, valid_items, kasa_pos)

        raise ValueError(
            f"Bilinmeyen strategy: {strategy}. "
            "Geçerli değerler: smart, smart_wait_priority, smart_no_wait, "
            "naive_list_order, naive_nearest"
        )

    def compare_strategies(self, start_pos, shopping_list, kasa_pos=(18, 18)):
        """Aynı liste için tüm stratejileri çalıştırıp süreleri döndürür."""
        results = {}
        for strategy in (
            "naive_list_order", "naive_nearest",
            "smart_no_wait", "smart_wait_priority", "smart"
        ):
            _, total_time, _, metrics = self.calculate_total_cost(
                start_pos=start_pos,
                shopping_list=shopping_list,
                strategy=strategy,
                kasa_pos=kasa_pos,
            )
            results[strategy] = {"total_time": total_time, "metrics": metrics}
        return results

    def smart_karar_ozeti(self):
        """Hibrit Smart'ın alt-strateji kazanım istatistiklerini döndürür."""
        total = sum(self.smart_win_counts.values())
        if total == 0:
            return {}
        return {
            k: {"count": v, "oran": v / total * 100}
            for k, v in self.smart_win_counts.items()
        }