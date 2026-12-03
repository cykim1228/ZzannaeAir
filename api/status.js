// 가장 최근 '가격 가져오기' 실행 상태와, 실행 중이면 완료율을 돌려준다.
const { latestRun, runProgress } = require("./_github");

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  try {
    const run = await latestRun();
    const running = Boolean(run) && run.status !== "completed";
    const progress = running ? await runProgress(run.headSha) : null;
    res.status(200).json({ running, progress, run });
  } catch (e) {
    res.status(502).json({ error: e.message });
  }
};
