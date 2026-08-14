import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class RfPipelineHostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tempdir = tempfile.TemporaryDirectory(prefix="gates-radio-rf-")
        cls.binary = pathlib.Path(cls._tempdir.name) / "test_rf_pipeline"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-I",
                str(ROOT / "tests" / "cpp"),
                "-I",
                str(ROOT / "include"),
                str(ROOT / "tests" / "cpp" / "test_rf_pipeline.cpp"),
                "-o",
                str(cls.binary),
            ],
            check=True,
            cwd=ROOT,
        )

    @classmethod
    def tearDownClass(cls):
        cls._tempdir.cleanup()

    def run_case(self, name):
        result = subprocess.run(
            [str(self.binary), name],
            check=False,
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_momentum_filter_glues_short_spike(self):
        self.run_case("filter")

    def test_ring_rejects_overwrite_and_preserves_order(self):
        self.run_case("ring")

    def test_rf_command_debounce_coalesces_hold_and_accepts_repress(self):
        self.run_case("rf_command_debounce")

    def test_stream_overrun_invalidates_inflight_decode(self):
        self.run_case("pulse_decode_integrity")

    def test_decoded_frames_reach_command_debouncer(self):
        self.run_case("decoded_frame_publication")

    def test_long_range_ook_uses_complete_momentum_am270_profile(self):
        self.run_case("long_range_ook")

    def test_came_fd852b_matches_momentum_waveform(self):
        self.run_case("came")

    def test_came_rejects_truncated_frame(self):
        self.run_case("came_truncated")

    def test_came_rejects_reversed_pairs(self):
        self.run_case("came_reversed")

    def test_nice_flo_matches_momentum_waveform(self):
        self.run_case("nice_flo")

    def test_gate_tx_matches_momentum_waveform(self):
        self.run_case("gate_tx")

    def test_nero_radio_matches_momentum_waveform(self):
        self.run_case("nero_radio")

    def test_holtek_matches_momentum_waveform(self):
        self.run_case("holtek")

    def test_clemsa_matches_momentum_waveform(self):
        self.run_case("clemsa")

    def test_doitrand_matches_momentum_waveform(self):
        self.run_case("doitrand")

    def test_multi_decoder_prefers_exact_momentum_protocols(self):
        self.run_case("multi_momentum")

    def test_princeton_requires_exact_repeated_24_bit_frames(self):
        self.run_case("princeton_strict")


if __name__ == "__main__":
    unittest.main()
