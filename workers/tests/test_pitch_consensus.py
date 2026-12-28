"""End-to-end chart arbitration with synthetic measurements in recording seconds."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from consensus import reconcile
from singing_notes import make_chart


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def observation(index, midi, confidence=0.92):
    return {"t": index / 100, "f0": hz(midi) if midi else None, "confidence": confidence}


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Studio numeric dependencies")
class ConsensusTests(unittest.TestCase):
    def test_two_pitch_detectors_confirm_a_falling_note_without_a_fake_second_attack(self):
        contour = [observation(i, 61 - 4 * i / 19) for i in range(20)]
        game = [(0, 0.2, 61)]
        lead = [{"start": 0, "end": 0.2, "role": "probable-lead"}]
        events, _ = make_chart(game, contour, 0.2, lead)
        self.assertEqual(events[0]["eligibility"], "preview-only")
        resolved = reconcile(events, game, contour, 0.2, lead, contour)
        self.assertEqual(len(resolved), 1)
        self.assertEqual(resolved[0]["eligibility"], "eligible")
        self.assertLess(resolved[0]["curve"][-1]["target_midi"], 58)
        self.assertGreater(resolved[0]["curve"][0]["target_midi"], 60)

    def test_unvoiced_release_is_not_scored_to_end_of_proposed_note(self):
        frames = [observation(i, 60 if i < 12 else None) for i in range(24)]
        events, _ = make_chart([(0, 0.24, 60)], frames, 0.24)
        result = reconcile(events, [], frames, 0.24, [], frames)
        self.assertLess(result[0]["end"], 0.15)
        self.assertEqual(events[0]["end"], 0.24)

    def test_low_salience_and_octave_disagreement_do_not_fill_an_empty_phrase(self):
        lead = [{"start": 0, "end": 0.2, "role": "probable-lead"}]
        frames = [observation(i, 58) for i in range(20)]
        for pitch, conf in [(58, 0.05), (70, 0.92), (None, 0.99)]:
            witness = [observation(i, pitch, conf) for i in range(20)]
            self.assertEqual(reconcile([], [(0, 0.2, 58)], frames, 0.2, lead, witness), [])

    def test_silence_separates_contours_and_backing_is_excluded(self):
        frames = [observation(i, 60 if i < 7 or i >= 12 else None) for i in range(30)]
        roles = [
            {"start": 0, "end": 0.2, "role": "probable-lead"},
            {"start": 0.2, "end": 0.3, "role": "backing"},
        ]
        result = reconcile([], [(0, 0.3, 60)], frames, 0.3, roles, frames)
        self.assertEqual(len(result), 2)
        self.assertLessEqual(result[0]["end"], 0.07)
        self.assertGreaterEqual(result[1]["start"], 0.11)
        self.assertLessEqual(result[1]["end"], 0.2)

    def test_both_contours_can_overrule_a_wrong_game_pitch_but_not_an_octave(self):
        roles = [{"start": 0, "end": 0.2, "role": "probable-lead"}]
        frames = [observation(i, 61) for i in range(20)]
        for game, expected in [(55, 1), (49, 0)]:
            result = reconcile([], [(0, 0.2, game)], frames, 0.2, roles, frames)
            self.assertEqual(len(result), expected)
            if result:
                self.assertAlmostEqual(result[0]["pitch_midi_float"], 61)

    def test_instrument_like_agreement_without_witness_stays_out_of_score(self):
        frames = [observation(i, 60) for i in range(20)]
        notes = [(0, 0.2, 60)]
        events, _ = make_chart(notes, frames, 0.2)
        weak = [observation(i, 60, 0.1) for i in range(20)]
        result = reconcile(
            events, notes, frames, 0.2, [{"start": 0, "end": 0.2, "role": "probable-lead"}], weak
        )
        self.assertEqual(result[0]["eligibility"], "preview-only")

    def test_release_supported_across_a_game_boundary_does_not_create_an_attack(self):
        frames = [observation(i, 60 if i <= 10 else None) for i in range(20)]
        witness = [observation(i, 60 if i < 13 else None) for i in range(20)]
        notes = [(0, 0.1, 60), (0.1, 0.2, 60)]
        events, _ = make_chart(notes, frames, 0.2)
        result = reconcile(
            events, notes, frames, 0.2, [{"start": 0, "end": 0.2, "role": "probable-lead"}], witness
        )
        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result[0]["end"], 0.125)

    def test_repetition_requires_local_pitch_and_matching_audio(self):
        import numpy as np
        from consensus import repeat_support

        rng = np.random.default_rng(8)
        audio = rng.normal(0, 0.1, 64000)
        frames = [observation(i, 65 if i < 160 or i == 300 or i >= 305 else None) for i in range(400)]
        witness = [observation(i, 65) for i in range(400)]
        notes = [(0.95, 1.05, 65), (2.95, 3.05, 59)]
        roles = [{"start": 0, "end": 4, "role": "probable-lead"}]
        events, _ = make_chart(notes, frames, 4, roles)
        self.assertEqual(repeat_support(events, frames, witness, audio), [])
        audio[32000:] = audio[:32000]
        self.assertEqual(repeat_support(events, frames, witness, audio), [])
        frames[300:302] = [observation(i, 65) for i in [300, 301]]
        self.assertEqual(len(repeat_support(events, frames, witness, audio)), 1)
        self.assertFalse(
            repeat_support(events, frames, [observation(i, None) for i in range(400)], audio)
        )

    def test_residual_of_exactly_35_ms_survives_float_rounding(self):
        lead = [{"start": 0, "end": 1, "role": "probable-lead"}]
        frames = [observation(i, 60 if i < 57 else 72) for i in range(100)]
        witness = [observation(i, 60 if 50 <= i < 57 else None) for i in range(100)]
        notes = [(0.5, 0.6, 64)]
        events, _ = make_chart(notes, frames, 1, lead)
        result = reconcile(events, notes, frames, 1, lead, witness)
        self.assertEqual([e["eligibility"] for e in result], ["eligible", "preview-only"])
        self.assertAlmostEqual(result[1]["end"] - result[1]["start"], 0.035)

    def test_reference_does_not_invoke_automatic_rescue(self):
        from studio import melody_stage

        chart = {"note_events": [{"start": 0.05, "end": 0.16, "midi": 60}]}
        job = {
            "duration": 0.2,
            "config": {"threads": 1, "singing": {"game": "unused", "rmvpe": "unused"}},
            "audio": "unused",
            "language": "en",
            "separation": "unused",
            "alignment": "unused",
        }
        metadata = {
            "vocal_phrases": {
                "phrases": [{"start_sample": 0, "end_sample": 8820, "decision": "replace-lead"}]
            },
            "lyrics_lines": [],
        }
        frames = [observation(i, 60) for i in range(20)]
        with (
            patch("studio.read_json", return_value=metadata),
            patch("studio.reference", return_value=(chart, {"source": "test"})),
            patch("singing_notes.Transcriber") as mock,
            patch("krk_lab.rmvpe.PitchDetector") as detector,
        ):
            mock.return_value.transcribe.return_value = ([], frames)
            result = melody_stage(job)
            detector.assert_not_called()
        self.assertEqual(result["melody_events"][0]["method"], "imported")
        self.assertEqual(result["metrics"]["supported_notes"], 1)


class PitchAdapterTests(unittest.TestCase):
    def test_invalid_model_source_is_rejected_before_execution(self):
        from krk_lab.rmvpe import verify

        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "rmvpe_rvc.py"
            file.write_text("raise AssertionError")
            with self.assertRaisesRegex(ValueError, "source"):
                verify(file, file)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "Studio torch dependencies")
    def test_thirty_second_seam_preserves_the_sample_clock(self):
        import numpy as np
        import torch
        from krk_lab.rmvpe import PitchDetector

        class ClockModel:
            def extract_mel(self, signal, center):
                return signal[::160]

            def mel2hidden(self, mel):
                return torch.from_numpy(mel)[None, :, None]

            def decode(self, hidden, thred):
                return 100 + hidden[:, 0] * 1_000_000

        detector = PitchDetector.__new__(PitchDetector)
        detector.model = ClockModel()
        frames = detector.detect(np.arange(480001) / 1_000_000)
        self.assertEqual(len(frames), 3001)
        self.assertEqual(frames[-1]["t"], 30)
        self.assertAlmostEqual(frames[-1]["f0"], 480100)
        self.assertAlmostEqual(frames[-2]["t"], 29.99)
