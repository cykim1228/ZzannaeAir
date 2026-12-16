# -*- coding: utf-8 -*-
"""가격을 가져와 data/flights.json에 저장한다.

    python scraper/fetch.py                           # config.json의 전체 노선, 모든 가격 출처
    python scraper/fetch.py --routes ICN-NRT,ICN-KIX  # 고른 노선만 (화면의 '가격 새로 가져오기'가 이렇게 부른다)
    python scraper/fetch.py --sources 7C              # 고른 출처만 (naver: 네이버 항공권, 7C: 제주항공)
    python scraper/fetch.py --limit 2                 # 앞에서 2개 노선만 (시험용)

가격 출처마다 일정을 따로 저장한다(일정의 src 칸). 화면은 같은 일정을 출처끼리 견줘 가장 싼 것을 보여준다.
이번에 가져오지 않은 노선·출처(고르지 않았거나 실패한 것)는 이전 파일의 값을 그대로 둔다.
노선마다 가져온 시각을 route_fetched_at에 적어, 화면이 노선별로 언제 가져온 가격인지 보여준다.
한 건도 못 가져오면 파일을 바꾸지 않고 오류로 끝낸다.
"""
import argparse, json, os, re, sys, urllib.request
from datetime import datetime, timezone, timedelta

import watch, jejuair
from progress import ProgressReporter

DATA_PATH = os.path.join(watch.ROOT, "data", "flights.json")
COLUMNS = ["o", "d", "dep", "ret", "price", "days", "air", "stops", "dur", "src"]
KST = timezone(timedelta(hours=9))
SOURCE_NAMES = {"naver": "네이버 항공권", jejuair.SOURCE: jejuair.NAME}
route_key = lambda o, d: f"{o}-{d}"


def load_previous():
    """이전 파일의 일정과 노선별 가져온 시각. 출처 칸이 없던 예전 일정은 네이버, 노선별 시각이 없던 예전 파일은 전체 가져온 시각을 쓴다."""
    if not os.path.exists(DATA_PATH):
        return [], {}
    with open(DATA_PATH, encoding="utf-8") as f:
        saved = json.load(f)
    rows = [dict(zip(saved["columns"], values)) for values in saved["rows"]]
    for r in rows:
        r.setdefault("src", "naver")
        r["src"] = r["src"] or "naver"
    times = dict(saved.get("route_fetched_at") or {})
    for r in rows:
        times.setdefault(route_key(r["o"], r["d"]), saved.get("fetched_at"))
    return rows, times


def pick_routes(config, args):
    routes = config["routes"]
    if args.routes:
        wanted = {key for key in re.split(r"[,\s]+", args.routes) if key}
        unknown = wanted - {route_key(o, d) for o, d in routes}
        if unknown:
            print(f"설정에 없는 노선은 건너뜀: {', '.join(sorted(unknown))}")
        routes = [r for r in routes if route_key(*r) in wanted]
    return routes[:args.limit] if args.limit else routes


def exchange_rates():
    """1원이 각 나라 돈으로 얼마인지 (예: {"JPY": 0.12}). 못 받으면 빈 사전 — 외국 출발 편은 그때 건너뛴다."""
    try:
        request = urllib.request.Request("https://open.er-api.com/v6/latest/KRW", headers={"User-Agent": "zzannae-air"})
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)["rates"]
    except Exception as e:
        print(f"환율을 받지 못함: {e}")
        return {}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--routes", help="가져올 노선. 쉼표로 구분 (예: ICN-NRT,GMP-HND). 비우면 전체")
    parser.add_argument("--sources", help="가져올 출처. 쉼표로 구분 (naver, 7C). 비우면 config.json의 sources 전체")
    parser.add_argument("--limit", type=int, help="앞에서 N개 노선만 조회")
    args = parser.parse_args()

    config = watch.load_config()
    routes = pick_routes(config, args)
    sources = [s for s in (args.sources.split(",") if args.sources else config.get("sources", ["naver"])) if s in SOURCE_NAMES]
    if not routes or not sources:
        print("가져올 노선이나 출처가 없습니다.")
        sys.exit(1)

    reporter = ProgressReporter(len(routes) * len(sources))
    rows, done, failed = [], set(), []   # done: 가져오기를 마친 (노선, 출처)
    try:
        for step, source in enumerate(sources):
            progress = lambda i, total, label, step=step: reporter.update(step * len(routes) + i, len(routes) * len(sources), label)
            if source == "naver":
                got, bad = watch.scan(routes, config, on_progress=lambda i, total, route_rows, label: progress(i, total, label))
                for r in got:
                    r["src"] = "naver"
                rows += got
                done |= {(route_key(r["o"], r["d"]), "naver") for r in got}
                failed += bad
            elif source == jejuair.SOURCE:
                got, ok, bad = jejuair.scan(routes, config, exchange_rates(), on_progress=progress)
                rows += got
                done |= {(route_key(o, d), source) for o, d in ok}
                failed += bad
    finally:
        reporter.finish(bool(done))
    if not done:
        print("한 건도 가져오지 못했습니다. 기존 데이터 파일은 그대로 둡니다.")
        sys.exit(1)

    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    all_keys = [route_key(o, d) for o, d in config["routes"]]
    previous_rows, times = load_previous()
    # 이번에 가져오지 못한 노선·출처(실패했거나 고르지 않은 것)는 이전 값을 유지한다.
    kept = [r for r in previous_rows if route_key(r["o"], r["d"]) in all_keys and (route_key(r["o"], r["d"]), r["src"]) not in done]
    for key, _ in done:
        times[key] = now

    payload = {
        "fetched_at": now,
        "failed": failed,
        "routes": all_keys,
        "trip_days": config["trip_days"],
        "sources": {s: SOURCE_NAMES[s] for s in config.get("sources", ["naver"]) if s in SOURCE_NAMES},
        "route_fetched_at": {key: times[key] for key in all_keys if times.get(key)},
        "airport_names": watch.AIRPORT_NAMES,
        "airport_countries": watch.AIRPORT_COUNTRIES,
        "airline_names": watch.AIRLINE_NAMES,
        "columns": COLUMNS,
        "rows": [[r.get(c) for c in COLUMNS] for r in rows + kept],
    }
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"\n저장: 노선·출처 {len(done)}개에서 {len(rows)}건 새로 가져옴, {len(kept)}건 이전 값 유지, 실패 {len(failed)}개")


if __name__ == "__main__":
    main()
