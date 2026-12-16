// GitHub Actions의 '가격 가져오기' 실행을 조회하고 시작하는 공통 함수.
// 토큰은 Vercel 환경변수 GITHUB_DISPATCH_TOKEN에 넣는다 (ZzannaeAir 저장소의 Actions 쓰기 권한).
const REPO = "cykim1228/ZzannaeAir";
const WORKFLOW = "fetch.yml";
const PROGRESS_CHECK_NAME = "price-fetch-progress"; // scraper/progress.py의 CHECK_NAME과 같아야 한다
const REPO_API = `https://api.github.com/repos/${REPO}`;
const WORKFLOW_API = `${REPO_API}/actions/workflows/${WORKFLOW}`;

function headers() {
  const token = process.env.GITHUB_DISPATCH_TOKEN;
  const base = { Accept: "application/vnd.github+json", "User-Agent": "zzannae-air" };
  return token ? { ...base, Authorization: `Bearer ${token}` } : base;
}

async function latestRun() {
  const res = await fetch(`${WORKFLOW_API}/runs?per_page=1`, { headers: headers() });
  if (!res.ok) throw new Error(`GitHub 조회 실패 (${res.status})`);
  const run = (await res.json()).workflow_runs[0];
  if (!run) return null;
  return { status: run.status, conclusion: run.conclusion, createdAt: run.created_at, updatedAt: run.updated_at, headSha: run.head_sha };
}

// 실행 중인 가져오기가 적어 둔 완료율. 아직 기록이 없으면 null.
async function runProgress(headSha) {
  const url = `${REPO_API}/commits/${headSha}/check-runs?check_name=${PROGRESS_CHECK_NAME}&status=in_progress&per_page=5`;
  const res = await fetch(url, { headers: headers() });
  if (!res.ok) return null;
  const checks = (await res.json()).check_runs || [];
  checks.sort((a, b) => new Date(b.started_at) - new Date(a.started_at));
  const match = checks.length && /^(\d+)\/(\d+)$/.exec(checks[0].output.title || "");
  if (!match) return null;
  return { done: Number(match[1]), total: Number(match[2]), label: checks[0].output.summary || "" };
}

// routes: ["ICN-NRT", ...]. 비우면 전체 노선을 가져온다.
async function startRun(routes = []) {
  const res = await fetch(`${WORKFLOW_API}/dispatches`, {
    method: "POST",
    headers: { ...headers(), "Content-Type": "application/json" },
    body: JSON.stringify({ ref: "main", inputs: { routes: routes.join(",") } }),
  });
  if (res.status !== 204) throw new Error(`GitHub 실행 요청 실패 (${res.status})`);
}

// 저장소에 올라간 가격 파일의 노선별 가져온 시각. 못 읽으면 null.
async function routeFetchedAt() {
  try {
    const res = await fetch(`https://raw.githubusercontent.com/${REPO}/main/data/flights.json`, { headers: { "User-Agent": "zzannae-air" } });
    if (!res.ok) return null;
    const data = await res.json();
    return data.route_fetched_at || null;
  } catch (e) {
    return null;
  }
}

module.exports = { routeFetchedAt, latestRun, runProgress, startRun, hasToken: () => Boolean(process.env.GITHUB_DISPATCH_TOKEN) };
