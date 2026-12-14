import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class EmergencyContactTests(unittest.TestCase):
    def test_dashboard_renders_india_emergency_call_links(self) -> None:
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(app_path)).run()

        call_links = {
            button.label: button.proto.url
            for button in app.sidebar.get("link_button")
        }

        self.assertEqual(call_links["Call 112"], "tel:112")
        self.assertEqual(call_links["Call 14416"], "tel:14416")


if __name__ == "__main__":
    unittest.main()
