import unittest

from atlas.repair import candidates, pairs


class TestRepair(unittest.TestCase):
    def test_reads_common_notice_forms(self):
        cases = {
            "DeprecationWarning: `round_` is deprecated as of NumPy 1.25.0, and will be removed "
            "in NumPy 2.0. Please use `round` instead.": ("round_", "round"),
            "DeprecationWarning: 'binom_test' is deprecated in favour of 'binomtest' from "
            "version 1.7.0 and will be removed in Scipy 1.12.0.": ("binom_test", "binomtest"),
            "DeprecationWarning: scipy.distance.wminkowski is deprecated and will be removed in "
            "SciPy 1.8.0, use scipy.distance.minkowski instead.":
                ("scipy.distance.wminkowski", "scipy.distance.minkowski"),
            "FutureWarning: The 'axis' keyword is deprecated, use 'by' instead.": ("axis", "by"),
            "DeprecationWarning: Use np.nan instead of np.NaN.": ("np.NaN", "np.nan"),
            "FutureWarning: product has been renamed to prod.": ("product", "prod"),
            "AttributeError: `np.mat` was removed in the NumPy 2.0 release. Use `np.asmatrix` "
            "instead.": ("np.mat", "np.asmatrix"),
        }
        for text, pair in cases.items():
            self.assertEqual(pairs([text])[:1], [pair], text)

    def test_ignores_notices_without_a_replacement(self):
        self.assertEqual(pairs(["DeprecationWarning: foo is deprecated and will be removed."]), [])

    def test_rewrites_names_keywords_and_moved_functions(self):
        note = ["DeprecationWarning: `round_` is deprecated. Please use `round` instead."]
        self.assertEqual(candidates(["np.round_(1.2, 1)\n"], note)[0], ["np.round(1.2, 1)\n"])
        moved = ["DeprecationWarning: `kron` has been deprecated in favour of `numpy.kron`."]
        got = candidates(["from scipy.linalg import kron\n", "scipy.linalg.kron(a, b)\n"], moved)
        self.assertIn(["import numpy\n", "numpy.kron(a, b)\n"], got)
        self.assertEqual(candidates(["x = 1\n"], note), [])

    def test_rewrites_option_strings_after_digits(self):
        note = ["FutureWarning: 'H' is deprecated, please use 'h' instead."]
        self.assertEqual(candidates(["pd.date_range('2020', periods=3, freq='6H')\n"], note)[0],
                         ["pd.date_range('2020', periods=3, freq='6h')\n"])

    def test_does_not_touch_longer_names(self):
        note = ["product has been renamed to prod."]
        self.assertEqual(candidates(["np.cumproduct(a) + np.product(a)\n"], note)[0],
                         ["np.cumproduct(a) + np.prod(a)\n"])


if __name__ == "__main__":
    unittest.main()
