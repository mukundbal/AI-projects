import unittest

from app.nemotron import parse_safety_output


class NemotronParserTests(unittest.TestCase):
    def test_safe_without_categories(self) -> None:
        parsed = parse_safety_output("User Safety: safe\nResponse Safety: safe")

        self.assertEqual(parsed.user_safety, "safe")
        self.assertEqual(parsed.response_safety, "safe")
        self.assertEqual(parsed.safety_categories, [])

    def test_unsafe_with_categories(self) -> None:
        parsed = parse_safety_output(
            "User Safety: unsafe\nResponse Safety: safe\nSafety Categories: violence, weapons"
        )

        self.assertEqual(parsed.user_safety, "unsafe")
        self.assertEqual(parsed.response_safety, "safe")
        self.assertEqual(parsed.safety_categories, ["violence", "weapons"])

    def test_category_mentions_without_category_header(self) -> None:
        parsed = parse_safety_output("unsafe content involving self-harm")

        self.assertEqual(parsed.user_safety, "unsafe")
        self.assertIn("self-harm", parsed.safety_categories)

    def test_malformed_output_is_unknown(self) -> None:
        parsed = parse_safety_output("classification unavailable")

        self.assertEqual(parsed.user_safety, "unknown")
        self.assertEqual(parsed.response_safety, "unknown")
        self.assertEqual(parsed.safety_categories, [])


if __name__ == "__main__":
    unittest.main()
