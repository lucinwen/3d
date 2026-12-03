import math
import unittest

from visual_semantic_metrics_lab import (
    SemanticAnswer,
    cosine,
    demo_report,
    psnr,
    ssim_uniform,
    summarize_semantic,
)


class VisualMetricsTests(unittest.TestCase):
    def test_identical_and_shifted_images(self):
        rows = demo_report()["images"]
        exact = rows["aligned"]
        shifted = rows["shift_right_1px"]
        self.assertEqual(exact["psnr_full"]["status"], "exact_match")
        self.assertIsNone(exact["psnr_full"]["db"])
        self.assertEqual(exact["ssim_uniform"]["mean"], 1.0)
        self.assertLess(shifted["ssim_uniform"]["mean"], 1.0)
        self.assertGreater(shifted["psnr_full"]["mse"], 0)

    def test_equal_pixel_error_need_not_mean_equal_ssim(self):
        rows = demo_report()["images"]
        flat, edge = rows["same_error_flat"], rows["same_error_feature"]
        self.assertEqual(flat["psnr_full"], edge["psnr_full"])
        self.assertNotAlmostEqual(flat["ssim_uniform"]["mean"], edge["ssim_uniform"]["mean"])
        self.assertEqual(flat["psnr_reference_roi"]["status"], "exact_match")
        self.assertGreater(edge["psnr_reference_roi"]["mse"], 0)

    def test_psnr_scale_and_unavailable_states(self):
        self.assertAlmostEqual(psnr([[0.0]], [[0.1]])["db"], 20.0)
        self.assertEqual(psnr(None, [[0.0]])["status"], "missing_reference")
        self.assertEqual(psnr([[0.0]], [[0.0]], [[False]])["status"], "empty_roi")
        with self.assertRaises(ValueError):
            psnr([[0.0]], [[math.nan]])
        with self.assertRaises(ValueError):
            psnr([[0.0]], [[0.0, 0.0]])
        with self.assertRaises(ValueError):
            ssim_uniform([[0.0]], [[0.0]])

    def test_cosine_inputs(self):
        self.assertAlmostEqual(cosine([1, 0], [4, 3]), 0.8)
        self.assertEqual(cosine([1, 0], [-1, 0]), -1.0)
        with self.assertRaises(ValueError):
            cosine([0, 0], [1, 0])

    def test_semantic_unknown_and_negative_expectations(self):
        result = demo_report()["semantic_stub"]["summary"]
        self.assertEqual(result["conditional_pass_rate"], 1.0)
        self.assertEqual(result["determinate_coverage"], 0.5)
        self.assertEqual(result["decision"], "review")
        self.assertEqual((result["unknown"], result["error"]), (1, 1))
        self.assertEqual(
            summarize_semantic([SemanticAnswer("brand", "front", "no", "yes", True)])["decision"], "fail"
        )
        self.assertIsNone(
            summarize_semantic([SemanticAnswer("brand", "front", "no", "unknown")])["conditional_pass_rate"]
        )
        with self.assertRaises(ValueError):
            item = SemanticAnswer("brand", "front", "no", "no")
            summarize_semantic([item, item])


if __name__ == "__main__":
    unittest.main()
