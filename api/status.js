// 가장 최근 '가격 가져오기' 실행 상태를 돌려준다.
const { latestRun } = require("./_github");

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  try {
    const run = await latestRun();
    res.status(200).json({ running: Boolean(run) && run.status !== "completed", run });
  } catch (e) {
    res.status(502).json({ error: e.message });
  }
};
