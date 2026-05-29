import shutil
import unittest
from pathlib import Path
import tempfile

from endgame.simulation import Simulation


class TestSimulation(unittest.TestCase):

    def test_run_sample_scenario_writes_duckdb(self):
        scenario_path = Path(__file__).resolve().parents[1] / "../scenario/01.1/01.1-no-savings-CPP-0.ini"
        scenario_path = scenario_path.resolve()
        self.assertTrue(scenario_path.exists())

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sample.duckdb"
            sim = Simulation(scenario_path, output_path)
            sim.run()
            self.assertTrue(output_path.exists())

            import duckdb

            conn = duckdb.connect(str(output_path))
            rows = conn.execute("SELECT scenario_file, year, total_cash_flow FROM yearly_cash_flow ORDER BY year").fetchall()
            conn.close()
            self.assertGreater(len(rows), 0)
            self.assertEqual(rows[0][0], str(scenario_path))

    def test_run_07_1_scenario_writes_duckdb(self):
        scenario_path = Path(__file__).resolve().parents[1] / "../scenario/07.1/07.1-pension-CPP-avg.ini"
        scenario_path = scenario_path.resolve()
        self.assertTrue(scenario_path.exists())

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sample07.1.duckdb"
            sim = Simulation(scenario_path, output_path)
            sim.run()
            self.assertTrue(output_path.exists())

            import duckdb

            conn = duckdb.connect(str(output_path))
            rows = conn.execute("SELECT COUNT(*) FROM yearly_cash_flow").fetchall()
            conn.close()
            self.assertEqual(rows[0][0], 15)

    def test_run_multiple_scenarios_writes_duckdb(self):
        scenario_root = Path(__file__).resolve().parents[1] / "../scenario"
        scenario_root = scenario_root.resolve()
        self.assertTrue(scenario_root.exists())

        supported_scenarios = [
            "01.1/01.1-no-savings-CPP-0.ini",
            "07.1/07.1-pension-CPP-avg.ini",
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            input_dir = Path(tmpdir) / "scenarios"
            input_dir.mkdir(parents=True)
            for relative in supported_scenarios:
                source = scenario_root / relative
                destination = input_dir / Path(relative).name
                shutil.copy(source, destination)

            output_dir = Path(tmpdir) / "duckdb-output"
            output_dir.mkdir(parents=True)

            from endgame.cli import run_multiple
            run_multiple(input_dir, output_dir)

            generated = sorted(output_dir.glob("*.duckdb"))
            self.assertEqual(len(generated), len(supported_scenarios))
            for db_file in generated:
                import duckdb

                conn = duckdb.connect(str(db_file))
                rows = conn.execute("SELECT COUNT(*) FROM scenario").fetchall()
                conn.close()
                self.assertEqual(rows[0][0], 1)


if __name__ == "__main__":
    unittest.main()
