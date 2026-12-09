import unittest
from unittest.mock import Mock, patch

import requests

from app.projects.milk_monitor.services import github_service


class TestDependabotPrs(unittest.TestCase):
    def test_filters_archived_repositories_and_checks_each_repo_once(self):
        def pr(repo, number):
            return {
                "repository_url": f"https://api.github.com/repos/ministryofjustice/{repo}",
                "number": number,
                "title": f"Dependency update {number}",
                "updated_at": f"2026-12-09T10:00:0{number}Z",
                "html_url": f"https://github.com/ministryofjustice/{repo}/pull/{number}",
            }

        prs = [pr("archived", 1), pr("active", 2), pr("active", 3)]

        def get(url, **kwargs):
            if url.endswith("/search/issues"):
                return Mock(status_code=200, json=Mock(return_value={"items": prs}))
            return Mock(json=Mock(return_value={"archived": url.endswith("/archived")}))

        with (
            patch.object(github_service, "get_github_headers", return_value={"Authorization": "test"}),
            patch.object(github_service.requests, "get", side_effect=get) as request,
            patch.object(github_service, "_get_pr_check_status", return_value="success") as checks,
        ):
            result = github_service.get_dependabot_prs()

        self.assertEqual(result["count"], 2)
        self.assertEqual([m["pr_number"] for m in result["messages"]], [3, 2])
        self.assertEqual(request.call_count, 3)
        self.assertEqual(checks.call_count, 2)
        self.assertTrue(all(call.args[1] == "ministryofjustice/active" for call in checks.call_args_list))

    def test_logs_metadata_failure_and_keeps_pr_visible(self):
        pr = {
            "repository_url": "https://api.github.com/repos/ministryofjustice/active",
            "number": 1,
            "title": "Dependency update",
            "updated_at": "2026-12-09T10:00:00Z",
            "html_url": "https://github.com/ministryofjustice/active/pull/1",
        }
        search = Mock(status_code=200, json=Mock(return_value={"items": [pr]}))
        with (
            patch.object(github_service, "get_github_headers", return_value={"Authorization": "test"}),
            patch.object(github_service.requests, "get", side_effect=[search, requests.Timeout("timeout")]),
            patch.object(github_service, "_get_pr_check_status", return_value="success"),
            self.assertLogs(github_service.logger, level="WARNING") as logs,
        ):
            result = github_service.get_dependabot_prs()

        self.assertEqual(result["count"], 1)
        self.assertIn("Failed to check archived status", logs.output[0])
