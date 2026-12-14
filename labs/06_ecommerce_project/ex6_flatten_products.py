"""6장 연습문제 6-2: orders.jsonl(주문 한 줄)을 상품 한 줄씩 펼쳐 order_products.csv로 저장하고 합계를 비교한다.

교재 저장소 폴더에서 실행 (먼저 ex6_export_orders.py로 orders.jsonl을 만든다):
    uv run labs/06_ecommerce_project/ex6_flatten_products.py

Elasticsearch에 접속하지 않고 파일만 읽습니다.
결과 파일: labs/06_ecommerce_project/output/order_products.csv
"""

import csv
import json
import sys
import unicodedata
from pathlib import Path

INPUT = Path(__file__).with_name("output") / "orders.jsonl"
OUTPUT = Path(__file__).with_name("output") / "order_products.csv"

if not INPUT.exists():
    sys.exit(f"{INPUT.name}이 없습니다. 먼저 uv run labs/06_ecommerce_project/ex6_export_orders.py 를 실행하세요.")

with INPUT.open(encoding="utf-8") as f:
    orders = [json.loads(line) for line in f]

# 주문 하나 → 상품 수만큼의 행. 주문 정보는 행마다 똑같이 반복된다
rows = []
empty_orders = []
for o in orders:
    products = o.get("products") or []
    if not products:
        empty_orders.append(o["order_id"])  # 상품 목록이 빈 주문: 행을 만들지 않고 따로 센다
    for p in products:
        rows.append(
            {
                "order_id": o["order_id"],
                "customer_id": o["customer_id"],
                "order_date": o["order_date"],
                "taxful_total_price": o["taxful_total_price"],
                "product_id": p.get("product_id", ""),
                "product_name": p.get("product_name", "").strip(),
                "quantity": p.get("quantity", ""),  # 필드가 없으면 빈칸
            }
        )

with OUTPUT.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: 엑셀에서 한글이 깨지지 않게
    writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

# ---- 비교 ----
order_count = len(orders)
unique_in_rows = len({r["order_id"] for r in rows})
order_total = sum(o["taxful_total_price"] for o in orders)       # 2. 주문 단위 합계 (정답)
naive_total = sum(r["taxful_total_price"] for r in rows)         # 3. 상품 행마다 주문 금액을 더함 (중복)
once_per_order = {}
for r in rows:
    once_per_order[r["order_id"]] = r["taxful_total_price"]      # 같은 주문번호는 한 번만 남는다
dedup_total = sum(once_per_order.values())                       # 4. 주문번호별로 한 번만 더함
qty_total = sum(r["quantity"] for r in rows if r["quantity"] != "")

print(f"저장: output/{OUTPUT.name}, {len(rows)}행 (머리글 제외)\n")


def pad(text, width):
    """한글은 화면에서 두 칸을 차지하므로, 화면 너비를 세어 오른쪽을 공백으로 채운다."""
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(width - shown, 0)


print(pad("1. 분석 대상 주문 수", 30) + f"{order_count:>12}")
print(pad("   펼친 상품 행 수", 30) + f"{len(rows):>12}")
print(pad("   펼친 결과의 고유 주문번호", 30) + f"{unique_in_rows:>12}")
print(pad("2. 주문 단위 금액 합계", 30) + f"{order_total:>12,.2f}")
print(pad("3. 상품 행 단순 합계", 30) + f"{naive_total:>12,.2f}  (2번보다 {naive_total - order_total:,.2f} 많음)")
print(pad("4. 주문번호별 한 번만 합계", 30) + f"{dedup_total:>12,.2f}  (2번과 같은가: {abs(dedup_total - order_total) < 0.01})")
print(f"\n상품 행 수 {len(rows)}, 상품 수량 합계 {qty_total}, 차이 {qty_total - len(rows)}")
print("(수량이 2 이상인 상품 행이 있으면 차이가 생긴다)")
print(f"상품 목록이 빈 주문: {len(empty_orders)}건 {empty_orders[:5]}")
