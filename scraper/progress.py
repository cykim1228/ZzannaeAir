# -*- coding: utf-8 -*-
"""GitHub Actions에서 실행될 때 진행 상황을 체크 런(check run)에 적는다.

사이트의 api/status가 이 체크 런을 읽어 '5 / 17개 노선' 같은 완료율을 보여준다.
PC에서 직접 실행할 때(토큰 없음)는 아무 일도 하지 않는다. 기록에 실패해도 가격 가져오기는 계속한다.
"""
import json, os, urllib.request

CHECK_NAME = "price-fetch-progress"  # api/_github.js의 PROGRESS_CHECK_NAME과 같아야 한다


class ProgressReporter:
    def __init__(self, total):
        self.token = os.environ.get("GITHUB_TOKEN")
        self.repo = os.environ.get("GITHUB_REPOSITORY")
        self.sha = os.environ.get("GITHUB_SHA")
        self.check_id = None
        if self.token and self.repo and self.sha:
            created = self._request("POST", f"/repos/{self.repo}/check-runs", {
                "name": CHECK_NAME, "head_sha": self.sha, "status": "in_progress",
                "output": {"title": f"0/{total}", "summary": "준비 중"},
            })
            self.check_id = created.get("id") if created else None

    def _request(self, method, path, payload):
        request = urllib.request.Request(
            "https://api.github.com" + path, method=method, data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                     "Content-Type": "application/json", "User-Agent": "zzannae-air"})
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return json.loads(response.read() or b"{}")
        except Exception as e:
            print(f"진행 상황 기록 실패: {e}")
            return None

    def update(self, done, total, label):
        if self.check_id:
            self._request("PATCH", f"/repos/{self.repo}/check-runs/{self.check_id}",
                          {"output": {"title": f"{done}/{total}", "summary": label}})

    def finish(self, success):
        if self.check_id:
            self._request("PATCH", f"/repos/{self.repo}/check-runs/{self.check_id}",
                          {"status": "completed", "conclusion": "success" if success else "failure"})
