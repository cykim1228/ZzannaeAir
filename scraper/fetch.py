# -*- coding: utf-8 -*-
"""가격을 가져와 data/flights.json에 저장한다.

    python scraper/fetch.py            # config.json의 전체 노선
    python scraper/fetch.py --limit 2  # 앞에서 2개 노선만 (시험용)

일부 노선이 실패하면 그 노선은 이전 파일의 값을 그대로 둔다.
한 노선도 못 가져오면 파일을 바꾸지 않고 오류로 끝낸다.
"""
import argparse, json, os, sys
from datetime import datetime, timezone, timedelta

import watch
from progress import ProgressReporter

DATA_PATH = os.path.join(watch.ROOT, "data", "flights.json")
COLUMNS = ["o", "d", "dep", "ret", "price", "days", "air", "stops", "dur"]
KST = timezone(timedelta(hours=9))


def load_previous_rows():
    if not os.path.exists(DATA_PATH):
        return []
    with open(DATA_PATH, encoding="utf-8") as f:
        saved = json.load(f)
    return [dict(zip(saved["columns"], values)) for values in saved["rows"]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="앞에서 N개 노선만 조회")
    args = parser.parse_args()

    config = watch.load_config()
    routes = config["routes"][:args.limit] if args.limit else config["routes"]
    reporter = ProgressReporter(len(routes))
    rows, failed = [], []
    try:
        rows, failed = watch.scan(routes, config,
                                  on_progress=lambda done, total, route_rows, label: reporter.update(done, total, label))
    finally:
        reporter.finish(bool(rows))
    if not rows:
        print("한 노선도 가져오지 못했습니다. 기존 데이터 파일은 그대로 둡니다.")
        sys.exit(1)

    # 이번에 못 가져온 노선(실패했거나 조회 대상이 아니었던 노선)은 이전 값을 유지한다.
    fetched = {(r["o"], r["d"]) for r in rows}
    wanted = {tuple(r) for r in config["routes"]}
    kept = [r for r in load_previous_rows() if (r["o"], r["d"]) in wanted - fetched]

    payload = {
        "fetched_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "failed": failed,
        "airport_names": watch.AIRPORT_NAMES,
        "airport_countries": watch.AIRPORT_COUNTRIES,
        "airline_names": watch.AIRLINE_NAMES,
        "columns": COLUMNS,
        "rows": [[r.get(c) for c in COLUMNS] for r in rows + kept],
    }
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"\n저장: {len(rows)}건 새로 가져옴, {len(kept)}건 이전 값 유지, 실패 노선 {len(failed)}개")


if __name__ == "__main__":
    main()
