// 고른 노선의 가격을 새로 가져오기 시작한다.
// 몸통: { routes: ["ICN-NRT", ...] }. 오늘 가져온 노선도 다시 가져오되, 방금(30분 안에) 가져온 노선은 뺀다.
// 이미 실행 중이면 새로 시작하지 않는다 (실행은 한 번에 하나).
const { latestRun, startRun, routeFetchedAt, hasToken } = require("./_github");

const ROUTE = /^[A-Z]{3}-[A-Z]{3}$/;
const MAX_ROUTES = 60;
const COOLDOWN_MINUTES = 30;
// "YYYY-MM-DD HH:MM"(한국 시간)으로부터 지난 분. 모르면 Infinity.
const minutesSince = at => { const t = Date.parse(String(at).replace(" ", "T") + ":00+09:00"); return isNaN(t) ? Infinity : (Date.now() - t) / 60000; };

function readRoutes(body) {
  if (typeof body === "string") { try { body = JSON.parse(body); } catch (e) { body = {}; } }
  const routes = body && Array.isArray(body.routes) ? body.routes : null;
  if (!routes || !routes.length || routes.length > MAX_ROUTES || !routes.every(r => typeof r === "string" && ROUTE.test(r))) return null;
  return [...new Set(routes)];
}

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") return res.status(405).json({ error: "POST만 받습니다." });
  if (!hasToken()) return res.status(500).json({ error: "서버에 GITHUB_DISPATCH_TOKEN이 설정되지 않았습니다." });
  const routes = readRoutes(req.body);
  if (!routes) return res.status(400).json({ error: "가져올 노선을 알 수 없습니다." });
  try {
    const run = await latestRun();
    if (run && run.status !== "completed") {
      return res.status(409).json({ error: "다른 검색의 가격을 가져오는 중입니다.", running: true });
    }
    const times = await routeFetchedAt();
    const stale = times ? routes.filter(key => minutesSince(times[key]) >= COOLDOWN_MINUTES) : routes;
    if (!stale.length) return res.status(429).json({ error: `고른 노선은 방금 가져왔습니다. ${COOLDOWN_MINUTES}분쯤 뒤에 다시 시도해 주세요.` });
    await startRun(stale);
    res.status(202).json({ ok: true, routes: stale });
  } catch (e) {
    res.status(502).json({ error: e.message });
  }
};
