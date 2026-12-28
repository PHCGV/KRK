"""Offline contracts. No model downloads and no production catalog writes."""

import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

from singing_notes import make_chart, repair_contours
from singing_ctc import match_refrains
from studio import reference


def region(role="probable-lead"):
    return [dict(start=0, end=1, role=role)]


def contour(hz):
    return [dict(t=i * 0.016, f0=hz, confidence=0.95) for i in range(63)]


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Studio numeric dependencies")
class MusicalTests(unittest.TestCase):
    def test_conflict_and_backing_do_not_score(self):
        events, issues = make_chart([(0, 0.5, 69), (0.5, 1, 81)], contour(440), 1, region())
        self.assertEqual([e["eligibility"] for e in events], ["eligible", "preview-only"])
        self.assertEqual(issues[0]["reason"], "pitch-conflict")
        self.assertEqual(make_chart([(0, 1, 69)], contour(440), 1, region("keep-backing"))[0], [])
        self.assertEqual(make_chart([(0, 1, 69)], contour(None), 1, region())[0], [])

    def test_imported_score_is_checked_against_audio(self):
        events, _ = make_chart([], contour(440), 1, region(), [dict(start=0, end=0.8, midi=57)])
        self.assertEqual(events[0]["eligibility"], "preview-only")
        self.assertNotIn("target_midi", events[0]["curve"][0])

    def test_sustained_note_recovered_only_with_periodic_evidence(self):
        import numpy as np

        signal = np.sin(2 * np.pi * 440 * np.arange(16000) / 16000)
        events = []
        repair_contours(events, contour(440), region(), np.zeros_like(signal), 1)
        repair_contours(events, contour(220), region(), signal, 1)
        repair_contours(events, contour(440), region("unknown"), signal, 1)
        self.assertFalse(events)
        repair_contours(events, contour(440), region(), signal, 1)
        self.assertEqual(len(events), 1)
        self.assertAlmostEqual(events[0]["pitch_midi_float"], 69)
        self.assertTrue(0 < events[0]["start"] < events[0]["end"] < 1)

    def test_repeat_requires_audio_evidence(self):
        import numpy as np

        sample = np.random.default_rng(3).normal(size=16000)
        rows = [
            dict(id="a", surface="abc", tokens=[], start=0, end=0.9, confidence=0.8, method="ctc"),
            dict(id="b", surface="abc", tokens=[], start=None, end=None, method="ctc"),
        ]
        match_refrains(rows, np.zeros(32000), 2)
        self.assertIsNone(rows[1]["start"])
        match_refrains(rows, np.tile(sample, 2), 2)
        self.assertAlmostEqual(rows[1]["start"], 1)
        self.assertEqual(rows[1]["evidence_ids"], ["a"])


class ReferenceTests(unittest.TestCase):
    def test_vtt_offset_and_binding(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "cue.vtt"
            file.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nOlá\n", encoding="utf8")
            ref = dict(
                file=file.name,
                kind="lyrics",
                offset="0.5",
                source_sha256="song",
                sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
            )
            job = dict(references=[ref], reference_root=root, source_sha256="song", duration=4)
            data, _ = reference(job, "lyrics")
            self.assertEqual(data["lines"][0]["start"], 1.5)
            self.assertEqual(data["lines"][0]["tokens"][0]["end"], 2.5)
            file.write_text("changed")
            with self.assertRaises(ValueError):
                reference(job, "lyrics")
            ref["removed"] = True
            self.assertEqual(reference(job, "lyrics"), ({}, {}))
