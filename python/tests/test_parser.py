import unittest
from pathlib import Path

from endgame.parser import parse_scenario_file


class TestScenarioParser(unittest.TestCase):

    def test_parse_simple_scenario(self):
        contents = """
syntax-version = v1.0.0
number-of-iterations = 1
simulation-start-date = 2028-01-01
simulation-end-date = 2042-12-31
date-of-birth = 1962-05-01
sex = male

accounts {
  bank {
    cash = 10000.00
    small-balance-limit = 4000.00
  }
}
"""
        path = Path("/tmp/test-scenario.ini")
        path.write_text(contents, encoding="utf-8")
        parsed = parse_scenario_file(path)

        self.assertEqual(parsed["syntax-version"], "v1.0.0")
        self.assertEqual(parsed["number-of-iterations"], 1)
        self.assertEqual(parsed["simulation-start-date"], "2028-01-01")
        self.assertEqual(parsed["accounts"]["bank"]["cash"], 10000.0)


if __name__ == "__main__":
    unittest.main()
