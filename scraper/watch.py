# -*- coding: utf-8 -*-
"""네이버 항공권의 '추천일정' 화면을 열어, 노선별로 출발일마다의 왕복 최저가를 가져온다.

추천일정은 여행 기간(N일 일정)을 정하면 앞으로 약 1년치 출발일별 최저가를 한 번에 보여준다.
이 모듈은 크롬에서 그 화면을 직접 눌러, 화면이 받아오는 데이터를 읽는다.
실행은 fetch.py가 맡는다.
"""
import json, os, random
from datetime import date, timedelta
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config.json")

AIRPORT_NAMES = {
    "ICN": "인천", "GMP": "김포",
    "NRT": "도쿄(나리타)", "HND": "도쿄(하네다)", "KIX": "오사카", "FUK": "후쿠오카",
    "NGO": "나고야", "CTS": "삿포로", "OKA": "오키나와", "KOJ": "가고시마", "KMJ": "구마모토",
    "HIJ": "히로시마", "OKJ": "오카야마", "TAK": "다카마쓰", "MYJ": "마쓰야마", "YGJ": "요나고",
    "FSZ": "시즈오카", "KKJ": "기타큐슈",
    "DAD": "다낭", "CXR": "나트랑", "PQC": "푸꾸옥", "HAN": "하노이", "SGN": "호찌민",
    "PVG": "상하이(푸둥)", "SHA": "상하이(훙차오)", "TAO": "칭다오", "PEK": "베이징", "DYG": "장자제",
    "XMN": "샤먼", "LJG": "리장",
    "TPE": "타이베이(타오위안)", "TSA": "타이베이(쑹산)", "KHH": "가오슝",
}
# 도착 공항이 속한 나라. 화면의 '여행지' 조건이 이 값으로 거른다. 여기 없는 공항은 일본으로 본다.
AIRPORT_COUNTRIES = {
    "DAD": "베트남", "CXR": "베트남", "PQC": "베트남", "HAN": "베트남", "SGN": "베트남",
    "PVG": "중국", "SHA": "중국", "TAO": "중국", "PEK": "중국", "DYG": "중국", "XMN": "중국", "LJG": "중국",
    "TPE": "대만", "TSA": "대만", "KHH": "대만",
}
AIRLINE_NAMES = {
    "KE": "대한항공", "OZ": "아시아나", "7C": "제주항공", "TW": "티웨이", "LJ": "진에어",
    "BX": "에어부산", "RS": "에어서울", "ZE": "이스타", "YP": "에어프레미아", "RF": "에어로케이",
    "MM": "피치", "ZG": "집에어", "JL": "일본항공", "NH": "ANA", "GK": "젯스타재팬",
    "ET": "에티오피아항공", "NQ": "에어재팬", "IJ": "스프링재팬",
    "VN": "베트남항공", "VJ": "비엣젯", "QH": "뱀부항공",
    "CA": "중국국제항공", "MU": "중국동방항공", "CZ": "중국남방항공", "FM": "상하이항공", "HO": "길상항공",
    "9C": "춘추항공", "SC": "산둥항공", "MF": "샤먼항공", "ZH": "선전항공", "HU": "하이난항공",
    "CI": "중화항공", "BR": "에바항공", "IT": "타이거에어", "JX": "스타럭스",
    "3U": "쓰촨항공", "UO": "홍콩익스프레스", "NX": "에어마카오", "WE": "파라타항공",
    "TR": "스쿠트", "QW": "칭다오항공", "9G": "선푸꾸옥항공", "CX": "캐세이퍼시픽", "HX": "홍콩항공",
    "GS": "톈진항공", "JH": "후지드림", "NU": "일본트랜스오션", "HD": "에어두",
}
KOREAN_WEEKDAYS = "월화수목금토일"
BASE_TRIP_DAYS = 4  # 처음 여는 검색의 일정 길이(3박 4일). 추천일정 화면이 이 길이로 시작한다.


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def search_url(origin, dest, depart, ret):
    return (f"https://flight.naver.com/flights/international/{origin}-{dest}-{depart}/"
            f"{dest}-{origin}-{ret}?adult=1&fareType=Y")


def is_recommend_response(resp):
    if "flight-api.naver.com/graphql" not in resp.url:
        return False
    return '"operationName":"GET_RECOMMEND_BY_CITY"' in (resp.request.post_data or "").replace(" ", "")


def read_rows(resp, origin, dest):
    """추천일정 응답에서 필요한 값만 추린다."""
    trip_days = json.loads(resp.request.post_data)["variables"]["tripDays"][0]
    rows = []
    for item in resp.json()["data"]["minPricesByDate"] or []:
        if not item.get("minPrice"):
            continue
        rows.append({
            "o": origin, "d": dest, "dep": item["departureDate"], "ret": item["returnDate"],
            "price": item["minPrice"], "days": item.get("tripDays") or trip_days,
            "air": item.get("airlineCodes") or [], "stops": item.get("stops"),
            # 편도 소요 시간(분). 네이버가 초 단위로 준다. 출발·도착 시각은 이 화면에 없다.
            "dur": round(item["duration"] / 60) if item.get("duration") else None,
        })
    return trip_days, rows


def fetch_route(page, origin, dest, wanted_days):
    """한 노선의 추천일정을 열고, wanted_days(예: [1,2,3,4,5,6]. 1은 당일치기, 6은 5박)의 출발일별 최저가를 모은다."""
    collected = {}

    def on_response(resp):
        if not is_recommend_response(resp):
            return
        try:
            trip_days, rows = read_rows(resp, origin, dest)
            collected[trip_days] = rows
        except Exception:
            pass

    def wait_for(trip_days, seconds=15):
        for _ in range(seconds * 4):
            if trip_days in collected:
                return True
            page.wait_for_timeout(250)
        return False

    depart = date.today() + timedelta(days=35)
    ret = depart + timedelta(days=BASE_TRIP_DAYS - 1)
    page.on("response", on_response)
    try:
        page.goto(search_url(origin, dest, depart.strftime("%Y%m%d"), ret.strftime("%Y%m%d")),
                  wait_until="domcontentloaded", timeout=45000)
        date_button = f"{depart:%m.%d}.{KOREAN_WEEKDAYS[depart.weekday()]}"
        page.get_by_text(date_button).first.click(timeout=20000)
        page.wait_for_timeout(2000)
        page.get_by_text("추천일정", exact=True).first.click(timeout=10000)
        if not wait_for(BASE_TRIP_DAYS):
            raise RuntimeError("추천일정 데이터가 오지 않음")

        # 'N일 일정' 옆의 −/+ 버튼(스핀 버튼)으로 일정 길이를 바꿔 가며 나머지를 받는다.
        spinner = page.locator('[role="spinbutton"]').first
        buttons = spinner.locator("button")
        for target in sorted(wanted_days, key=lambda n: abs(n - BASE_TRIP_DAYS)):
            for _ in range(12):
                current = int(spinner.get_attribute("aria-valuenow"))
                if current == target:
                    break
                buttons.nth(1 if target > current else 0).click(timeout=10000)
                page.wait_for_timeout(900)
            if int(spinner.get_attribute("aria-valuenow")) != target:
                # 화면이 그 길이까지 내려가거나 올라가지 않으면 그 길이만 빼고 나머지는 계속 받는다.
                print(f"  {origin}-{dest}: {target}일 일정은 화면에서 고를 수 없어 건너뜀")
                continue
            if not wait_for(target):
                raise RuntimeError(f"{target}일 일정 데이터가 오지 않음")
    finally:
        page.remove_listener("response", on_response)

    return [row for days in wanted_days for row in collected.get(days, [])]


def scan(routes, config, on_progress=None, should_stop=None):
    """노선을 차례로 조회한다. 한 노선이 끝날 때마다 on_progress(done, total, rows_or_None, label)를 부른다."""
    delay_min, delay_max = config["delay_seconds"]
    all_rows, failed = [], []
    with sync_playwright() as p:
        # 창을 숨기는 모드(headless)에서는 네이버가 데이터를 주지 않아, 일반 창을 화면 밖 위치에 띄운다.
        args = ["--window-position=-32000,-32000"] if config.get("hide_window") else []
        browser = p.chromium.launch(channel="chrome", headless=config["headless"], args=args)
        page = browser.new_context(locale="ko-KR", viewport={"width": 1280, "height": 1000}).new_page()
        for i, (origin, dest) in enumerate(routes, 1):
            if should_stop and should_stop():
                break
            label = f"{AIRPORT_NAMES.get(origin, origin)} → {AIRPORT_NAMES.get(dest, dest)}"
            rows = None
            try:
                rows = fetch_route(page, origin, dest, config["trip_days"])
            except Exception as e:
                print(f"[{i}/{len(routes)}] {label} 오류: {' / '.join(str(e).splitlines()[:4])}")
            if rows:
                all_rows.extend(rows)
                print(f"[{i}/{len(routes)}] {label} {len(rows)}건, 최저 {min(r['price'] for r in rows):,}원")
            else:
                rows = None
                failed.append(label)
                print(f"[{i}/{len(routes)}] {label} 가격을 못 읽음")
            if on_progress:
                on_progress(i, len(routes), rows, label)
            if i < len(routes):
                page.wait_for_timeout(random.uniform(delay_min, delay_max) * 1000)
        browser.close()
    return all_rows, failed
