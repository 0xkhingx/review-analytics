"""Generate sample CSV + naive 10k-row stress file for Wk3 before/after numbers."""
import csv
import random

BASE = [
    ("love it, amazing quality and fast delivery", 5),
    ("terrible, broken on arrival, awful support", 1),
    ("it was okay, nothing special", 3),
    ("overpriced and slow delivery", 2),
    ("great support, very happy", 5),
]
random.seed(7)
with open("sample_reviews.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["source", "external_id", "author", "text", "rating", "created_at"])
    for i in range(200):
        t, r = random.choice(BASE)
        w.writerow(["demo", f"ext-{i}", f"user-{i}", t, r, "2026-08-01T10:00:00"])
    w.writerow(["demo", "ext-1", "dupe", "love it, amazing quality and fast delivery", 5, "2026-08-01T10:00:00"])
    w.writerow(["demo", "", "bad-row", "", "NaN", "not-a-date"])
print("wrote sample_reviews.csv")
with open("stress_10k.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["source", "external_id", "author", "text", "rating", "created_at"])
    for i in range(10000):
        t, r = random.choice(BASE)
        w.writerow(["stress", f"s-{i}", f"u-{i}", f"{t} #{i % 50}", r, "2026-08-02T10:00:00"])
print("wrote stress_10k.csv")
