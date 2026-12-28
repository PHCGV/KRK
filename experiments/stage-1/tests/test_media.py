import array
import math
import subprocess
import tempfile
import unittest
from pathlib import Path

from krk_lab.media import inventory, mix_stems, normalize, synthetic
from krk_lab.storage import digest


class MediaTests(unittest.TestCase):
    def test_unicode_inventory_decode_and_preserve_original(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / '【Ado】 teste (日本語) & voz.wav'
            synthetic(source, seconds=1.5)
            before = digest(source)
            record = inventory(root)['tracks'][0]
            self.assertEqual(record['sha256'], before)
            self.assertEqual(record['id'], 'sha256:' + before)
            self.assertEqual(record['media']['sample_rate'], 16000)
            self.assertAlmostEqual(record['media']['duration'], 1.5, places=2)
            self.assertEqual(record['decode']['status'], 'valid')
            normalize(source, root / 'output' / 'normalized.wav')
            self.assertEqual(digest(source), before)

    def test_corruption_is_recorded_and_empty_corpus_is_not_success(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertFalse(inventory(root)['complete'])
            (root / 'corrupt.mp3').write_bytes(b'not an mp3')
            result = inventory(root)
            self.assertEqual(result['tracks'][0]['decode']['status'], 'invalid')
            self.assertFalse(result['complete'])

    def test_normalization_cannot_overwrite_original(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'test.wav'
            synthetic(source, seconds=.1)
            with self.assertRaises(ValueError):
                normalize(source, source)

    def test_mix_stems_adds_backing_without_modifying_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first_tone = root / 'first-tone.wav'
            second_tone = root / 'second-tone.wav'
            accompaniment = root / 'accompaniment.wav'
            backing_vocals = root / 'backing-vocals.wav'
            output = root / 'candidate.wav'
            synthetic(first_tone, seconds=1.5, frequency=440)
            synthetic(second_tone, seconds=1.5, frequency=440)
            for source, destination in ((first_tone, accompaniment), (second_tone, backing_vocals)):
                subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source),
                                '-af', 'volume=2.5', '-c:a', 'pcm_f32le', str(destination)],
                               capture_output=True, check=True)
            before = (digest(accompaniment), digest(backing_vocals))

            result = mix_stems(accompaniment, backing_vocals, output)

            decoded = subprocess.run(
                ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(output), '-f', 'f32le',
                 '-ac', '1', '-ar', '16000', '-'], capture_output=True, check=True).stdout
            mixed = array.array('f')
            mixed.frombytes(decoded)
            original_pcm = subprocess.run(
                ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(accompaniment), '-f', 'f32le',
                 '-ac', '1', '-ar', '16000', '-'], capture_output=True, check=True).stdout
            original = array.array('f')
            original.frombytes(original_pcm)
            mixed_rms = math.sqrt(sum(sample * sample for sample in mixed[8000:12000]) / 4000)
            original_rms = math.sqrt(sum(sample * sample for sample in original[8000:12000]) / 4000)

            self.assertAlmostEqual(result['duration'], 1.5, places=2)
            self.assertGreater(mixed_rms, original_rms)
            self.assertLessEqual(max(abs(sample) for sample in mixed), .951)
            self.assertEqual((digest(accompaniment), digest(backing_vocals)), before)

    def test_mix_stems_rejects_mismatched_timeline_and_output_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = root / 'first.wav'
            second = root / 'second.wav'
            output = root / 'candidate.wav'
            synthetic(first, seconds=1)
            synthetic(second, seconds=1.5)

            with self.assertRaises(ValueError):
                mix_stems(first, second, output)
            self.assertFalse(output.exists())

            with self.assertRaises(ValueError):
                mix_stems(first, first, first)


if __name__ == '__main__':
    unittest.main()
