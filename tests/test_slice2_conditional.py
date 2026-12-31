"""Slice 2 conditional freeze path, kept in a module that imports
no product code so its skip is observable in the suite run output
even while no product code exists.

Synthetic fixtures only. This file is synthetic, names no domain
and no curator, and is marked synthetic.
"""
import unittest


class TestConditionalFreezePathWaiting(unittest.TestCase):
    def test_ac02_positive_freeze_path_waits_on_r4(self):
        """AC-02 positive path, conditional: a case frozen as a
        member of a set by a curator freeze action, exercisable
        only when a domain named curator is on the record under
        R-4, NOT DECIDED under N-016. Mapped at Slice 6 as
        waiting, not as a Step 13 test that can pass now."""
        self.skipTest("AC-02 positive freeze path waits on R-4, "
                      "NOT DECIDED under N-016")


if __name__ == "__main__":
    unittest.main()
