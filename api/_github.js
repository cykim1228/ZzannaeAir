// GitHub Actions의 '가격 가져오기' 실행을 조회하고 시작하는 공통 함수.
// 토큰은 Vercel 환경변수 GITHUB_DISPATCH_TOKEN에 넣는다 (ZzannaeAir 저장소의 Actions 쓰기 권한).
const REPO = "cykim1228/ZzannaeAir";
const WORKFLOW = "fetch.yml";
const API = `https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}`;

function headers() {
  const token = process.env.GITHUB_DISPATCH_TOKEN;
  const base = { Accept: "application/vnd.github+json", "User-Agent": "zzannae-air" };
  return token ? { ...base, Authorization: `Bearer ${token}` } : base;
}

async function latestRun() {
  const res = await fetch(`${API}/runs?per_page=1`, { headers: headers() });
  if (!res.ok) throw new Error(`GitHub 조회 실패 (${res.status})`);
  const run = (await res.json()).workflow_runs[0];
  if (!run) return null;
  return { status: run.status, conclusion: run.conclusion, createdAt: run.created_at, updatedAt: run.updated_at };
}

async function startRun() {
  const res = await fetch(`${API}/dispatches`, {
    method: "POST",
    headers: { ...headers(), "Content-Type": "application/json" },
    body: JSON.stringify({ ref: "main" }),
  });
  if (res.status !== 204) throw new Error(`GitHub 실행 요청 실패 (${res.status})`);
}

module.exports = { latestRun, startRun, hasToken: () => Boolean(process.env.GITHUB_DISPATCH_TOKEN) };
