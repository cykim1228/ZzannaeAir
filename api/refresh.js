// 가격 가져오기를 시작한다. 이미 실행 중이거나 방금 가져왔으면 새로 시작하지 않는다.
const { latestRun, startRun, hasToken } = require("./_github");

const COOLDOWN_MINUTES = 30;

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") return res.status(405).json({ error: "POST만 받습니다." });
  if (!hasToken()) return res.status(500).json({ error: "서버에 GITHUB_DISPATCH_TOKEN이 설정되지 않았습니다." });
  try {
    const run = await latestRun();
    if (run && run.status !== "completed") {
      return res.status(409).json({ error: "이미 가져오는 중입니다.", running: true });
    }
    if (run && run.conclusion === "success") {
      const minutesAgo = (Date.now() - new Date(run.updatedAt).getTime()) / 60000;
      if (minutesAgo < COOLDOWN_MINUTES) {
        const wait = Math.ceil(COOLDOWN_MINUTES - minutesAgo);
        return res.status(429).json({ error: `방금 가져왔습니다. ${wait}분 뒤에 다시 시도해 주세요.` });
      }
    }
    await startRun();
    res.status(202).json({ ok: true });
  } catch (e) {
    res.status(502).json({ error: e.message });
  }
};
