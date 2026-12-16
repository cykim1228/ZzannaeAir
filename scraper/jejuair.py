# -*- coding: utf-8 -*-
"""제주항공 공식 사이트의 '최저가 달력'에서 출발일별 편도 최저가를 읽어 왕복 가격을 만든다.

제주항공은 편도로 팔기 때문에, 가는 날 편도 최저가 + 오는 날 편도 최저가가 곧 왕복 최저가다.
달력은 한 번에 90일까지 받을 수 있고, 운임에 세금·유류할증료를 더한 값이 총액이다.
외국 출발 편(오는 편)은 그 나라 돈으로 오므라 fetch.py가 넘겨주는 환율로 원화로 바꾼다.
제주항공이 다니지 않는 노선은 빈 결과가 오고, 그 노선은 실패가 아니라 '가격 없음'으로 본다.
"""
import random
from datetime import date, timedelta, datetime
from playwright.sync_api import sync_playwright

SOURCE = "7C"
NAME = "제주항공"
HOME = "https://www.jejuair.net/ko/main/base/index.do"
WINDOW_DAYS = 90     # 달력 한 번에 받을 수 있는 날 수 (더 길면 서버가 거절한다)
HORIZON_DAYS = 360   # 앞으로 이만큼까지 본다. 아직 열리지 않은 날은 가격이 비어 온다.

CALENDAR_JS = """async ([origin, dest, start, end]) => {
  const res = await fetch('https://sec.jejuair.net/ko/ibe/booking/searchlowestFareCalendarInPeriod.json', {
    method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
    body: JSON.stringify({tripRoute: [{searchStartDate: start, searchEndDate: end, originAirport: origin, destinationAirport: dest}],
                          passengers: [{type: 'ADT', count: '1'}]})});
  if (!res.ok) throw new Error('HTTP ' + res.status);
  return await res.json();
}"""


def one_way(page, origin, dest, rates):
    """출발일("YYYYMMDD") → 원화 편도 최저가. 제주항공이 다니지 않는 노선이면 None."""
    fares, served = {}, False
    start = date.today() + timedelta(days=1)
    end_all = date.today() + timedelta(days=HORIZON_DAYS)
    while start <= end_all:
        end = min(start + timedelta(days=WINDOW_DAYS - 1), end_all)
        body = page.evaluate(CALENDAR_JS, [origin, dest, start.isoformat(), end.isoformat()])
        if body.get("code") != "0000":
            raise RuntimeError(f"달력 응답 오류 {body.get('code')}")
        lowfares = (body.get("data") or {}).get("lowfares")
        if lowfares is None:
            return None if not served else fares   # 다니지 않는 노선
        served = True
        currency = lowfares.get("currencyCode")
        priced = 0
        for market in lowfares.get("lowFareDateMarkets") or []:
            amount = market.get("lowestFareAmount")
            if market.get("noFlights") or not amount:
                continue
            total = (amount.get("fareAmount") or 0) + (amount.get("taxesAndFeesAmount") or 0)
            if currency != "KRW":
                if currency not in rates:
                    continue
                total = total / rates[currency]
            fares[market["cvtDepartureDate"]] = total
            priced += 1
        if not priced and fares:
            break   # 앞쪽에 가격이 있었는데 이 구간이 비었으면 아직 안 열린 날이다
        start = end + timedelta(days=1)
        page.wait_for_timeout(random.uniform(600, 1200))
    return fares


def round_trips(origin, dest, out, back, trip_days):
    rows = []
    for dep, out_price in out.items():
        dep_day = datetime.strptime(dep, "%Y%m%d").date()
        for days in trip_days:
            ret = (dep_day + timedelta(days=days - 1)).strftime("%Y%m%d")
            if ret in back:
                rows.append({"o": origin, "d": dest, "dep": dep, "ret": ret, "price": int(round((out_price + back[ret]) / 100) * 100),
                             "days": days, "air": [SOURCE], "stops": 0, "dur": None, "src": SOURCE})
    return rows


def scan(routes, config, rates, on_progress=None):
    """노선마다 왕복 가격을 만든다. 돌려주는 값: (일정 목록, 성공한 노선 집합, 실패한 노선 이름 목록).
    다니지 않는 노선은 일정 0건으로 '성공'에 넣는다 (이전 값을 남기지 않도록)."""
    all_rows, done, failed = [], set(), []
    with sync_playwright() as p:
        args = ["--window-position=-32000,-32000"] if config.get("hide_window") else []
        browser = p.chromium.launch(channel="chrome", headless=config["headless"], args=args)
        page = browser.new_context(locale="ko-KR").new_page()
        try:
            page.goto(HOME, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3000)
        except Exception as e:
            print(f"{NAME} 첫 화면을 열지 못함: {e}")
        for i, (origin, dest) in enumerate(routes, 1):
            label = f"{NAME} {origin}→{dest}"
            try:
                out = one_way(page, origin, dest, rates)
                back = one_way(page, dest, origin, rates) if out else None
                rows = round_trips(origin, dest, out, back, config["trip_days"]) if out and back else []
                all_rows.extend(rows)
                done.add((origin, dest))
                print(f"[{i}/{len(routes)}] {label} {len(rows)}건" + (f", 최저 {min(r['price'] for r in rows):,}원" if rows else " (다니지 않거나 가격 없음)"))
            except Exception as e:
                failed.append(label)
                print(f"[{i}/{len(routes)}] {label} 오류: {' / '.join(str(e).splitlines()[:3])}")
            if on_progress:
                on_progress(i, len(routes), label)
        browser.close()
    return all_rows, done, failed
