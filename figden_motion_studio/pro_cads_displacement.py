"""Stage 5 preparatory paired displacement diagnostics; not qualification."""
import math
import unittest


def displacement_metrics(baseline, candidate):
    """Return Euclidean RMS and maximum in caller-established common units."""
    if len(baseline) != len(candidate) or not baseline:
        raise ValueError("matching nonempty vertex arrays required")
    distances = []
    for a, b in zip(baseline, candidate):
        if len(a) != 3 or len(b) != 3:
            raise ValueError("three coordinates required")
        if any(type(x) not in (int, float) or not math.isfinite(x)
               for x in (*a, *b)):
            raise ValueError("finite coordinates required")
        d = math.dist(a, b)
        if not math.isfinite(d):
            raise ValueError("unrepresentable displacement")
        distances.append(d)
    peak = max(distances)
    rms = peak * math.sqrt(math.fsum((d / peak)**2 for d in distances)
                           / len(distances)) if peak else 0.0
    return {"rms": rms, "maximum": peak}


class SyntheticDisplacementTests(unittest.TestCase):
    def test_494_frames(self):
        for frame in range(494):
            result = displacement_metrics([(frame, 0, 0), (0, 0, 0)],
                                          [(frame, 3, 4), (0, 0, 0)])
            self.assertEqual(result["maximum"], 5)
            self.assertAlmostEqual(result["rms"], 5 / math.sqrt(2))

    def test_zero(self):
        self.assertEqual(displacement_metrics([(0, 0, 0)], [(0, 0, 0)]),
                         {"rms": 0.0, "maximum": 0.0})

    def test_invalid(self):
        for a, b in [([], []), ([(0, 0, 0)], []),
                     ([(0, 0, 0)], [(math.nan, 0, 0)]),
                     ([(1e308, 0, 0)], [(-1e308, 0, 0)])]:
            with self.assertRaises(ValueError):
                displacement_metrics(a, b)


if __name__ == "__main__":
    unittest.main()
