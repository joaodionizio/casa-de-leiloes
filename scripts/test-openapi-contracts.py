"""Exercise reproducibility and drift detection without modifying tracked artifacts."""
import runpy
import tempfile
import unittest
from pathlib import Path

contracts = runpy.run_path(str(Path(__file__).with_name("openapi-contracts.py")))


class ContractGenerationTest(unittest.TestCase):
    def test_repeated_generation_and_stale_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            generated = contracts["generate"](Path(first))
            repeated = contracts["generate"](Path(second))
            for source, target in zip(generated, repeated, strict=True):
                self.assertTrue(contracts["matches"](source, target))
                target.write_bytes(target.read_bytes() + b"\n")
                self.assertFalse(contracts["matches"](source, target))
                target.unlink()
                self.assertFalse(contracts["matches"](source, target))


if __name__ == "__main__":
    unittest.main()
