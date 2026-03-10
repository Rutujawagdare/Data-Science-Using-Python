#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Three OS demos in one file + looping menu:
  1) Sleeping Barber (Synchronization)
  2) Odd–Even Thread Synchronization (Coordination)
  3) Threaded Matrix Multiplication (Parallel Processing)

Run interactively:  python os_three_in_one.py
Run directly:       python os_three_in_one.py 1|2|3
"""

import sys
import time
import random
import threading
from queue import Queue


# ============================================================
# 1) SLEEPING BARBER
# ============================================================

class SleepingBarberShop:
    """
    Classic Sleeping Barber:
      - Limited chairs in waiting room (Queue with maxsize)
      - Customers arrive randomly; if full, they leave
      - Barber sleeps if no customers; wakes when signaled
    """
    def __init__(
        self,
        num_chairs=3,
        total_customers=12,
        min_arrival=0.05,
        max_arrival=0.25,
        haircut_time=(0.15, 0.40),
    ):
        self.waiting_room = Queue(maxsize=num_chairs)
        self.total_customers = total_customers
        self.min_arrival = min_arrival
        self.max_arrival = max_arrival
        self.haircut_time = haircut_time

        self._customers_served = 0
        self._served_lock = threading.Lock()

        self._cv = threading.Condition()
        self._shop_open = True  # becomes False after last arrival

        self._t_barber = threading.Thread(target=self._barber, name="Barber")
        self._t_generator = threading.Thread(target=self._customer_generator, name="Arrivals")

    def _barber(self):
        while True:
            with self._cv:
                while self.waiting_room.empty() and self._shop_open:
                    print("[Barber] No customers. Sleeping...")
                    self._cv.wait()
                if not self._shop_open and self.waiting_room.empty():
                    print("[Barber] Closing shop. Going home.")
                    break
                cust_id = self.waiting_room.get()

            # cut hair outside the condition lock
            print(f"[Barber] Cutting hair for Customer {cust_id} ✂️")
            time.sleep(random.uniform(*self.haircut_time))
            print(f"[Barber] Finished Customer {cust_id}")

            with self._served_lock:
                self._customers_served += 1

    def _customer_generator(self):
        for cid in range(1, self.total_customers + 1):
            time.sleep(random.uniform(self.min_arrival, self.max_arrival))
            if self.waiting_room.full():
                print(f"[Door] Customer {cid} leaves (no free chair).")
                continue
            self.waiting_room.put(cid)
            print(f"[Door] Customer {cid} sits in waiting room ({self.waiting_room.qsize()} waiting).")
            with self._cv:
                self._cv.notify()  # wake barber if asleep

        # signal the end of arrivals
        with self._cv:
            self._shop_open = False
            self._cv.notify_all()

    def run(self):
        print("\n=== Sleeping Barber Demo ===")
        self._t_barber.start()
        self._t_generator.start()

        # Wait for arrivals to finish, then let barber drain queue & exit
        self._t_generator.join()
        self._t_barber.join()

        with self._served_lock:
            served = self._customers_served
        print(f"[Summary] Customers served: {served}. Waiting room capacity: {self.waiting_room.maxsize}\n")


# ============================================================
# 2) ODD–EVEN THREAD SYNCHRONIZATION
# ============================================================

def run_odd_even(n=30):
    """
    Two threads print 1..n in order:
      - Odd thread prints odd numbers
      - Even thread prints even numbers
    Uses a Condition to hand off turns deterministically.
    """
    print("\n=== Odd–Even Thread Synchronization Demo ===")
    cond = threading.Condition()
    state = {"next": 1}  # next number to print

    def worker(parity):  # parity: 1 for odd, 0 for even
        for x in range(1, n + 1):
            if x % 2 != parity:
                continue
            with cond:
                while state["next"] != x:
                    cond.wait()
                # my turn
                print(x, end=" ", flush=True)
                state["next"] += 1
                cond.notify_all()

    t_odd = threading.Thread(target=worker, args=(1,), name="Odd")
    t_even = threading.Thread(target=worker, args=(0,), name="Even")
    t_odd.start(); t_even.start()
    t_odd.join(); t_even.join()
    print("\n[Done]\n")


# ============================================================
# 3) THREADED MATRIX MULTIPLICATION
# ============================================================

def matmul_threaded(A, B, workers=6):
    """
    Multiply A (r x k) with B (k x c) using row-partitioned threads.
    Returns (C, elapsed_seconds).
    """
    r, k, c = len(A), len(A[0]), len(B[0])
    Bt = list(zip(*B))  # transpose for cache-friendly column access
    C = [[0] * c for _ in range(r)]

    # Prepare chunks of rows for threads
    rows_per = max(1, (r + workers - 1) // workers)
    chunks = [(i, min(i + rows_per, r)) for i in range(0, r, rows_per)]

    def worker(r0, r1):
        for i in range(r0, r1):
            Ai = A[i]
            row_out = C[i]
            for j in range(c):
                s = 0
                Bj = Bt[j]
                for x in range(k):
                    s += Ai[x] * Bj[x]
                row_out[j] = s

    threads = [threading.Thread(target=worker, args=(r0, r1)) for (r0, r1) in chunks]
    t0 = time.time()
    for t in threads: t.start()
    for t in threads: t.join()
    t1 = time.time()
    return C, (t1 - t0)

def demo_matrix_multiply(rows=120, mid=150, cols=100, workers=6):
    print("\n=== Threaded Matrix Multiplication Demo ===")
    random.seed(0)
    A = [[random.randint(0, 9) for _ in range(mid)] for _ in range(rows)]
    B = [[random.randint(0, 9) for _ in range(cols)] for _ in range(mid)]
    C, dt = matmul_threaded(A, B, workers=workers)
    print(f"[Done] Result is {rows}x{cols}, computed with {workers} thread(s) in {dt:.3f}s")
    print("Sample C[0][:10]:", C[0][:10], "\n")


# ============================================================
# MENU / CLI
# ============================================================

def run_menu_once(choice: str | None):
    if choice == "1":
        # You can tweak numbers here for your demo/report
        shop = SleepingBarberShop(
            num_chairs=3,
            total_customers=12,
            min_arrival=0.05,
            max_arrival=0.25,
            haircut_time=(0.15, 0.40),
        )
        shop.run()

    elif choice == "2":
        try:
            n = int(input("Print up to N (default 30): ") or "30")
        except ValueError:
            n = 30
        run_odd_even(n)

    elif choice == "3":
        try:
            rows = int(input("Rows of A (default 120): ") or "120")
            mid  = int(input("Cols of A / Rows of B (default 150): ") or "150")
            cols = int(input("Cols of B (default 100): ") or "100")
            workers = int(input("Threads (default 6): ") or "6")
        except ValueError:
            rows, mid, cols, workers = 120, 150, 100, 6
        demo_matrix_multiply(rows, mid, cols, workers)

    else:
        print("Unknown choice. Use 1, 2, or 3.")

def main():
    # Allow direct run via argv
    if len(sys.argv) > 1:
        run_menu_once(sys.argv[1].strip())
        return

    # Looping menu
    while True:
        print(
            "\nChoose a demo to run:\n"
            "  1) Sleeping Barber\n"
            "  2) Odd–Even Thread Synchronization\n"
            "  3) Threaded Matrix Multiplication\n"
            "  q) Quit"
        )
        choice = input("> ").strip().lower()
        if choice in {"q", "quit", "exit"}:
            print("Goodbye!")
            break
        run_menu_once(choice)

if __name__ == "__main__":
    main()
