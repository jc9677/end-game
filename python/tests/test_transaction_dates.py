import unittest
from datetime import date

from endgame.transaction_dates import TransactionDates


class TestTransactionDates(unittest.TestCase):

    def test_single_month_day_pattern(self):
        pattern = TransactionDates("*-02-15")
        self.assertTrue(pattern.matches(date(2028, 2, 15)))
        self.assertFalse(pattern.matches(date(2028, 2, 16)))

    def test_multiple_patterns_combined(self):
        pattern = TransactionDates("*-02-15,*-05-15,*-08-15,*-11-15")
        self.assertTrue(pattern.matches(date(2028, 5, 15)))
        self.assertFalse(pattern.matches(date(2028, 5, 16)))

    def test_exact_date_range(self):
        pattern = TransactionDates("2028-01-01..2028-12-31")
        self.assertTrue(pattern.matches(date(2028, 12, 31)))
        self.assertFalse(pattern.matches(date(2029, 1, 1)))


if __name__ == "__main__":
    unittest.main()
