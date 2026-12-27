"""Unit tests for scripts/check_required_product_indexes.py."""

import io
import json
import os
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_required_product_indexes as checker


class _FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self._payload).encode("utf-8")


class ProductIndexAuthTests(unittest.TestCase):
    def test_github_json_omits_auth_header_without_token(self):
        seen_headers = {}

        def fake_urlopen(request, timeout=30):
            seen_headers.update(dict(request.header_items()))
            return _FakeResponse({"ok": True})

        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "ignored", "GH_TOKEN": "ignored"}):
            with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                data = checker.github_json("https://api.github.com/repos/o/r")

        self.assertEqual(data, {"ok": True})
        self.assertNotIn("Authorization", seen_headers)

    def test_github_json_sends_bearer_only_when_token_provided(self):
        seen_headers = {}
        fixture_auth = "fixture-cross-repo-token"

        def fake_urlopen(request, timeout=30):
            seen_headers.update(dict(request.header_items()))
            return _FakeResponse({"ok": True})

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            checker.github_json("https://api.github.com/repos/o/r", token=fixture_auth)

        self.assertEqual(seen_headers.get("Authorization"), f"Bearer {fixture_auth}")

    def test_tip_commit_allows_private_repo_with_token(self):
        fixture_auth = "fixture-cross-repo-token"

        def fake_urlopen(request, timeout=30):
            if request.full_url.endswith("/repos/sorensencc-dotcom/TRM"):
                return _FakeResponse({"private": True, "default_branch": "main"})
            return _FakeResponse(
                {
                    "sha": "abc123",
                    "commit": {
                        "author": {"date": "2026-12-20T10:00:00Z"},
                        "committer": {"date": "2026-12-20T11:00:00Z"},
                    },
                }
            )

        with mock.patch.dict(os.environ, {"PRODUCT_INDEX_GITHUB_TOKEN": fixture_auth}):
            with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                branch, sha, _stamp, field = checker.tip_commit("sorensencc-dotcom/TRM")

        self.assertEqual(branch, "main")
        self.assertEqual(sha, "abc123")
        self.assertEqual(field, "committer")

    def test_tip_commit_reports_missing_token_on_404_when_unauthenticated(self):
        err = urllib.error.HTTPError(
            "https://api.github.com/repos/sorensencc-dotcom/TRM",
            404,
            "Not Found",
            hdrs=None,
            fp=io.BytesIO(b'{"message":"Not Found"}'),
        )
        with mock.patch.dict(os.environ, {"PRODUCT_INDEX_GITHUB_TOKEN": ""}):
            with mock.patch("urllib.request.urlopen", side_effect=err):
                with self.assertRaises(RuntimeError) as ctx:
                    checker.tip_commit("sorensencc-dotcom/TRM")

        self.assertIn("PRODUCT_INDEX_GITHUB_TOKEN", str(ctx.exception))


class AutoScopeTests(unittest.TestCase):
    SHA = "395f27b" + "0" * 32 + "1"

    def test_pull_request_scopes_to_base_branch(self):
        env = {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_BASE_REF": "main"}
        self.assertEqual(checker._auto_touched_since(env), "origin/main")

    def test_push_scopes_to_before_commit(self):
        env = {"GITHUB_EVENT_NAME": "push", "PRODUCT_INDEX_PUSH_BEFORE": self.SHA}
        self.assertEqual(checker._auto_touched_since(env), self.SHA)

    def test_push_without_usable_before_checks_everything(self):
        for before in ("", "0" * 40, "not-a-sha"):
            env = {"GITHUB_EVENT_NAME": "push", "PRODUCT_INDEX_PUSH_BEFORE": before}
            self.assertIsNone(checker._auto_touched_since(env), before)

    def test_schedule_and_manual_runs_check_everything(self):
        for event in ("schedule", "workflow_dispatch", None):
            env = {"PRODUCT_INDEX_PUSH_BEFORE": self.SHA}
            if event:
                env["GITHUB_EVENT_NAME"] = event
            self.assertIsNone(checker._auto_touched_since(env), event)


if __name__ == "__main__":
    unittest.main()
