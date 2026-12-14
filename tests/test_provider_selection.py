import unittest

from main import build_parser
from providers import create_provider


class ProviderSelectionTests(unittest.TestCase):
    def test_provider_factory_rejects_unknown_provider(self) -> None:
        with self.assertRaisesRegex(
            ValueError, "Supported: 'mock' and 'gemini'"
        ):
            create_provider("unsupported-provider")

    def test_cli_accepts_mock_and_gemini(self) -> None:
        parser = build_parser()

        for provider in ("mock", "gemini"):
            with self.subTest(provider=provider):
                args = parser.parse_args(["run", "--provider", provider])
                self.assertEqual(args.provider, provider)


if __name__ == "__main__":
    unittest.main()
