import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from environment import load_env_file


class EnvironmentLoaderTests(unittest.TestCase):
    def test_loads_values_and_preserves_existing_environment(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / ".env"
            env_path.write_text(
                'GEMINI_API_KEY="from-file"\nGEMINI_MODEL=gemini-3.5-flash-lite\n',
                encoding="utf-8-sig",
            )
            with patch.dict(os.environ, {"GEMINI_API_KEY": "already-set"}, clear=True):
                load_env_file(env_path)

                self.assertEqual(os.environ["GEMINI_API_KEY"], "already-set")
                self.assertEqual(
                    os.environ["GEMINI_MODEL"], "gemini-3.5-flash-lite"
                )


if __name__ == "__main__":
    unittest.main()
