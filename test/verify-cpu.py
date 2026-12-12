"""CPU-only verify_mix regression checks on small, generated waveforms."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
import verify_mix as verify


class VerifyTest(unittest.TestCase):
    def test_intersample_warning_and_silent_reference(self):
        # fs/4 at pi/4 phase peaks between samples. Taper avoids endpoint ringing.
        sr = 44100
        n = np.arange(sr)
        tone = .98 * np.sin(np.pi * n / 2 + np.pi / 4) * np.hanning(sr)
        with tempfile.TemporaryDirectory() as folder:
            target, ref, out = [str(Path(folder) / p) for p in ("mix.wav", "ref.wav", "qc.json")]
            sf.write(target, tone, sr)
            sf.write(ref, np.zeros(sr), sr)
            with patch.object(sys, "argv", ["verify_mix", target, "--ref", ref, "--json", out]), \
                    contextlib.redirect_stdout(io.StringIO()):
                verify.main()
            result = json.loads(Path(out).read_text(encoding="utf-8"))
        self.assertLess(result["target"]["peak_db"], -3)
        self.assertAlmostEqual(result["target"]["true_peak_db"], 20 * np.log10(.98), delta=.02)
        self.assertFalse(next(x["pass"] for x in result["checks"] if x["item"] == "真峰值上限"))
        self.assertIsNone(result["reference"]["lufs"])
        self.assertIsNone(result["reference"]["stereo_corr"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(verify.show(result["reference"], None, -14)[0]["pass"])

    def test_stereo_seams_and_invalid_input(self):
        y = np.zeros((257, 2))
        y[63:65, 1] = .8
        whole = verify.true_peak_db(y)
        self.assertGreater(whole, verify.true_peak_db(y, oversample=1))
        for block in (7, 64, 65):
            self.assertEqual(verify.true_peak_db(y, block=block), whole)
        for bad in (np.array([]), np.array([np.nan]), np.array([np.inf])):
            with self.assertRaises(ValueError):
                verify.true_peak_db(bad)


if __name__ == "__main__":
    unittest.main()
