import unittest

from geometry_metrics_lab import Grid, Sample, build_report, fixture_samples, geometric_metrics, occupancy_iou


class GeometryMetricsLabTests(unittest.TestCase):
    def setUp(self):
        self.report = build_report()

    def metrics(self, case):
        return self.report["surface_cases"][case]["metrics"]

    def test_identical_and_flipped_normals(self):
        self.assertEqual(self.metrics("identical")["chamfer_mean_l2_mm"], 0)
        self.assertEqual(self.metrics("identical")["f_score"], 1)
        flipped = self.metrics("flipped_normals")
        self.assertEqual(flipped["chamfer_mean_l2_mm"], 0)
        self.assertEqual(flipped["normal_consistency_oriented"], -1)
        self.assertEqual(flipped["normal_consistency_unoriented"], 1)

    def test_missing_tail_and_strict_threshold(self):
        missing = self.metrics("missing_tail")
        self.assertEqual(missing["precision"], 1)
        self.assertAlmostEqual(missing["recall"], 11 / 21)
        self.assertAlmostEqual(missing["f_score"], 11 / 16)
        self.assertAlmostEqual(missing["chamfer_mean_l2_mm"], 55 / 42)
        self.assertEqual(missing["hausdorff_max_mm"], 10)

    def test_outlier_can_disappear_from_robust_tail(self):
        outlier = self.metrics("single_outlier")
        self.assertAlmostEqual(outlier["chamfer_mean_l2_mm"], 5 / 22)
        self.assertAlmostEqual(outlier["chamfer_mean_squared_l2_mm2"], 25 / 11)
        self.assertEqual(outlier["hausdorff_max_mm"], 10)
        self.assertEqual(outlier["hausdorff_max_directed_p95_mm"], 0)
        self.assertEqual(self.metrics("repeated_outlier")["hausdorff_max_directed_p95_mm"], 10)

    def test_repeating_samples_reweights_unchanged_support(self):
        once, repeated = self.metrics("single_outlier"), self.metrics("repeated_outlier")
        self.assertGreater(repeated["chamfer_mean_l2_mm"], once["chamfer_mean_l2_mm"])
        self.assertEqual(repeated["hausdorff_max_mm"], once["hausdorff_max_mm"])

    def test_absent_reference_and_empty_prediction_are_distinct(self):
        cases = self.report["surface_cases"]
        self.assertEqual(cases["no_reference"]["reason"], "reference_absent")
        self.assertEqual(cases["empty_prediction"]["reason"], "prediction_empty")
        self.assertIsNone(cases["no_reference"]["metrics"])
        self.assertIsNone(cases["empty_prediction"]["metrics"])

    def test_shared_occupancy_grid(self):
        grid_case = self.report["grid_case"]["result"]
        self.assertEqual(grid_case["intersection_cells"], 2)
        self.assertEqual(grid_case["union_cells"], 4)
        self.assertEqual(grid_case["iou"], 0.5)
        grid = Grid("canonical_xyz", (0.0, 0.0, 0.0), 1.0, (4, 1, 1))
        shifted = Grid("canonical_xyz", (1.0, 0.0, 0.0), 1.0, (4, 1, 1))
        self.assertIsNone(occupancy_iou(set(), set(), grid, grid)["iou"])
        with self.assertRaises(ValueError):
            occupancy_iou({(0, 0, 0)}, {(0, 0, 0)}, grid, shifted)
        with self.assertRaises(ValueError):
            occupancy_iou({(4, 0, 0)}, set(), grid, grid)

    def test_invalid_coordinates_normals_and_threshold(self):
        reference = fixture_samples()
        with self.assertRaises(ValueError):
            geometric_metrics(reference, reference, 0)
        with self.assertRaises(ValueError):
            geometric_metrics((Sample((float("nan"), 0, 0), (0, 0, 1)),), reference, 1)
        with self.assertRaises(ValueError):
            geometric_metrics((Sample((0, 0, 0), (0, 0, 0)),), reference, 1)

    def test_common_scaling_and_threshold_scaling(self):
        def scale(samples):
            return tuple(Sample(tuple(3 * value for value in s.position), s.normal) for s in samples)

        reference = fixture_samples()
        prediction = reference[:11]
        original = geometric_metrics(prediction, reference, 1)["metrics"]
        scaled = geometric_metrics(scale(prediction), scale(reference), 3)["metrics"]
        self.assertAlmostEqual(scaled["chamfer_mean_l2_mm"], 3 * original["chamfer_mean_l2_mm"])
        self.assertAlmostEqual(scaled["chamfer_mean_squared_l2_mm2"], 9 * original["chamfer_mean_squared_l2_mm2"])
        self.assertEqual(scaled["f_score"], original["f_score"])


if __name__ == "__main__":
    unittest.main()
