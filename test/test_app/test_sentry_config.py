import unittest
from unittest.mock import patch

import sentry_sdk

from app.shared.config.sentry_config import configure_sentry


class TestSentryConfig(unittest.TestCase):
    def test_configures_real_sdk_with_tracing(self):
        sdk_init = sentry_sdk.init

        def init_without_network(**options):
            return sdk_init(
                **options,
                transport=lambda event: None,
                default_integrations=False,
            )

        try:
            with patch(
                "app.shared.config.sentry_config.sentry_sdk.init",
                side_effect=init_without_network,
            ):
                configure_sentry("https://public@example.invalid/1", "test")

            client = sentry_sdk.get_client()
            self.assertEqual(client.options["environment"], "test")
            self.assertEqual(client.options["traces_sample_rate"], 0.1)
            self.assertIn("flask", client.integrations)
        finally:
            sdk_init(dsn="", default_integrations=False)
