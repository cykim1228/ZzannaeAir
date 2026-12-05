# 짠내항공 (ZzannaeAir)

인천·김포 출발 일본·베트남·중국·대만 왕복 항공권을 가장 싼 일정부터 보여주는 화면입니다.

## 구성

| 경로 | 역할 |
|---|---|
| `index.html` | 화면. `data/flights.json`을 읽어 숙박·요일·출발일 조건으로 걸러 보여줍니다 |
| `data/flights.json` | 가져온 가격 데이터 (자동 갱신) |
| `scraper/` | 네이버 항공권 추천일정 화면에서 출발일별 최저가를 읽는 프로그램 |
| `config.json` | 가져올 노선과 일정 길이 |
| `.github/workflows/fetch.yml` | GitHub 서버에서 가격을 가져와 데이터 파일을 갱신 (수동 실행) |
| `api/` | 화면의 '가격 새로 가져오기' 버튼이 부르는 Vercel 함수. 위 실행을 시작시키고 상태를 알려줍니다 |

## 직접 실행

```bash
pip install -r scraper/requirements.txt
python scraper/fetch.py            # 전체 노선
python scraper/fetch.py --limit 2  # 시험용
```

크롬이 설치돼 있어야 합니다. 화면은 저장소 폴더에서 `python -m http.server`로 띄워 확인할 수 있습니다.

## 알아둘 점

- 가격은 네이버 항공권이 최근 조회 결과로 보여주는 값이라 실제 예약 가격과 다를 수 있습니다.
- 가져오기는 버튼을 눌렀을 때만 실행되고, 한 번 가져온 뒤 30분 동안은 다시 시작되지 않습니다.
- Vercel 프로젝트 환경변수 `GITHUB_DISPATCH_TOKEN`에 이 저장소의 Actions 쓰기 권한이 있는 GitHub 토큰이 필요합니다.
