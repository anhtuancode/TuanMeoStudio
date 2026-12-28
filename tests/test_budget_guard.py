import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from budget_guard import reserve
class BudgetTests(unittest.TestCase):
    def test_zero(self):
        with self.assertRaises(ValueError): reserve({},.1,0)
    def test_reserved(self):
        with self.assertRaises(ValueError): reserve({"x":{"actual_cost":.1,"reserved_cost":.2}},.1,.3)
        self.assertEqual(reserve({},.1,.3),"0.1")
