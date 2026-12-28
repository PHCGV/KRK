import sys
import hashlib
import math
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.compare_models import choose
from scripts.compare_separation import (bve_candidate_components, candidate_settings, create_rms_matched_clips,
                                        create_uvr_bve_reduced_mix,
                                        create_uvr_bve_lead_difference,
                                        render_review_with_matching)
from scripts.match_review_levels import match_existing_report
from krk_lab.storage import digest, read_json, write_json


class ModelChoiceTests(unittest.TestCase):
    def test_new_separator_changes_model_without_repeating_rejected_parameter_variants(self):
        config = {'models': {'separation': 'baseline.onnx'}, 'threads': 4}
        candidates = candidate_settings(config, 'candidate.ckpt')
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0][1]['models']['separation'], 'candidate.ckpt')
        self.assertEqual(config['models']['separation'], 'baseline.onnx')

    def test_bve_candidate_keeps_model_target_and_unclassified_residual_distinct(self):
        stage1 = {'vocals': Path('stage1-vocals.wav'), 'instrumental': Path('stage1-instrumental.wav')}
        bve = {'vocals': Path('bve-vocals-output.wav'), 'instrumental': Path('bve-residual.wav')}

        components = bve_candidate_components(stage1, bve)

        self.assertEqual(components['vocal_target'], bve['vocals'])
        self.assertEqual(components['instrumental'], stage1['instrumental'])
        self.assertEqual(components['residual_candidate'], bve['instrumental'])
        self.assertNotIn('backing_vocals', components)
        self.assertNotIn('lead_candidate', components)

    def test_no_independent_reference_never_produces_an_accuracy_winner(self):
        self.assertEqual(choose([{'model': 'large', 'reference_error': None}])['status'], 'exploratory')

    def test_text_error_precedes_memory_and_time(self):
        rows = [{'model': 'small', 'reference_error': .4, 'peak_rss': 1, 'seconds': 1},
                {'model': 'turbo', 'reference_error': .1, 'peak_rss': 2, 'seconds': 4},
                {'model': 'large', 'reference_error': .1, 'peak_rss': 3, 'seconds': 2}]
        self.assertEqual(choose(rows)['candidate'], 'turbo')


@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg is required')
class RmsMatchedClipTests(unittest.TestCase):
    def _write_tone(self, path, amplitude):
        sample_rate = 16000
        with wave.open(str(path), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(sample_rate)
            frames = [int(amplitude * 32767 * math.sin(2 * math.pi * 440 * i / sample_rate))
                      for i in range(sample_rate * 2)]
            audio.writeframes(struct.pack('<' + 'h' * len(frames), *frames))

    def test_matches_rms_without_boost_clipping_or_touching_raw_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            quiet, loud = root / 'quiet.wav', root / 'loud.wav'
            self._write_tone(quiet, .35)
            self._write_tone(loud, .55)
            original_hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in (quiet, loud)]
            excerpts = [
                {'candidate': 'A-original', 'path': str(quiet), 'region': {'start': 11, 'end': 14}},
                {'candidate': 'D-test', 'path': str(loud), 'region': {'start': 11, 'end': 14}},
            ]

            matched = create_rms_matched_clips(excerpts, root / 'matched')

            self.assertEqual(len(matched), 2)
            self.assertTrue(all(Path(item['path']).is_file() for item in matched))
            self.assertTrue(all(item['gain_db'] <= 0 for item in matched))
            levels = [item['rms_dbfs_after'] for item in matched]
            self.assertLessEqual(max(levels) - min(levels), .15)
            self.assertTrue(all(item['peak_dbfs_after'] <= -.9 for item in matched))
            for item, original in zip(matched, (quiet, loud)):
                with wave.open(str(original), 'rb') as raw, wave.open(item['path'], 'rb') as result:
                    self.assertEqual(result.getnframes() / result.getframerate(),
                                     raw.getnframes() / raw.getframerate())
            self.assertEqual(original_hashes,
                             [hashlib.sha256(path.read_bytes()).hexdigest() for path in (quiet, loud)])

    def test_rejects_silence_instead_of_inventing_a_gain(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            silent = root / 'silent.wav'
            with wave.open(str(silent), 'wb') as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(16000)
                audio.writeframes(b'\x00\x00' * 16000)
            with self.assertRaisesRegex(ValueError, 'silent|silence'):
                create_rms_matched_clips([
                    {'candidate': 'A-original', 'path': str(silent),
                     'region': {'start': 0, 'end': 1}},
                ], root / 'matched')

    def test_uvr_bve_conditioning_mixes_vocal_with_ten_percent_instrumental(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            accompaniment, vocals = root / 'inst.wav', root / 'vocals.wav'
            conditioned = root / 'conditioned.wav'
            self._write_tone(accompaniment, .2)
            self._write_tone(vocals, .3)
            original_hashes = [digest(path) for path in (accompaniment, vocals)]

            result = create_uvr_bve_reduced_mix(accompaniment, vocals, conditioned)

            self.assertTrue(conditioned.is_file())
            self.assertEqual(result['sample_rate'], 16000)
            self.assertEqual(result['channels'], 1)
            self.assertAlmostEqual(result['duration'], 2.0, delta=.001)
            self.assertEqual(original_hashes, [digest(path) for path in (accompaniment, vocals)])
            self.assertNotEqual(digest(conditioned), digest(vocals))
            decoded = subprocess.run(
                ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(conditioned), '-f', 'f32le',
                 '-acodec', 'pcm_f32le', '-ac', '1', '-ar', '16000', 'pipe:1'],
                check=True, capture_output=True,
            ).stdout
            sample_index = 10
            observed = struct.unpack_from('<f', decoded, sample_index * 4)[0]
            expected = (.3 + .1 * .2) * math.sin(2 * math.pi * 440 * sample_index / 16000)
            self.assertAlmostEqual(observed, expected, delta=.001)

    def test_uvr_bve_lead_difference_matches_upstream_target_minus_master_formula(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            master_vocal, bve_target = root / 'master-vocal.wav', root / 'bve-target.wav'
            difference = root / 'difference.wav'
            self._write_tone(master_vocal, .2)
            self._write_tone(bve_target, .35)
            original_hashes = [digest(path) for path in (master_vocal, bve_target)]

            result = create_uvr_bve_lead_difference(master_vocal, bve_target, difference)

            self.assertTrue(difference.is_file())
            self.assertEqual(result['sample_rate'], 16000)
            self.assertEqual(result['channels'], 1)
            self.assertAlmostEqual(result['duration'], 2.0, delta=.001)
            self.assertEqual(original_hashes, [digest(path) for path in (master_vocal, bve_target)])
            decoded = subprocess.run(
                ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(difference), '-f', 'f32le',
                 '-acodec', 'pcm_f32le', '-ac', '1', '-ar', '16000', 'pipe:1'],
                check=True, capture_output=True,
            ).stdout
            sample_index = 10
            observed = struct.unpack_from('<f', decoded, sample_index * 4)[0]
            expected = (.35 - .2) * math.sin(2 * math.pi * 440 * sample_index / 16000)
            self.assertAlmostEqual(observed, expected, delta=.001)

    def test_uvr_bve_conditioning_rejects_misaligned_stems(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            accompaniment, vocals = root / 'inst.wav', root / 'vocals.wav'
            self._write_tone(accompaniment, .2)
            with wave.open(str(vocals), 'wb') as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b'\0\0' * 16000)
            with self.assertRaisesRegex(ValueError, 'sample rate'):
                create_uvr_bve_reduced_mix(accompaniment, vocals, root / 'conditioned.wav')

    def test_review_page_keeps_raw_and_rms_matched_previews_distinct(self):
        region = {'start': 11, 'end': 14, 'intent': 'preserve-backing-response'}
        evidence = {
            'review': {'regions': [region]},
            'excerpts': [{'region': region, 'candidate': 'A-original', 'path': '/tmp/raw.wav'}],
            'level_matched_excerpts': [
                {'region': region, 'candidate': 'A-original', 'path': '/tmp/matched.wav'}],
        }
        with tempfile.TemporaryDirectory() as directory:
            render_review_with_matching(Path(directory), evidence)
            page = (Path(directory) / 'index.html').read_text(encoding='utf-8')
        self.assertIn('Saída bruta', page)
        self.assertIn('Volume pareado por RMS', page)
        self.assertIn('raw.wav', page)
        self.assertIn('matched.wav', page)
        self.assertIn('não mede vazamento vocal', page)

    def test_bve_review_page_disclaims_uvr_gui_rebalance_and_unverified_stem_roles(self):
        region = {'start': 11, 'end': 14, 'intent': 'preserve-backing-response'}
        evidence = {
            'review': {'regions': [region]},
            'composition': {'strategy': 'bve-direct-model-pass'},
            'excerpts': [{'region': region, 'candidate': 'E-BVE-two-stage', 'path': '/tmp/bve.wav'}],
        }
        with tempfile.TemporaryDirectory() as directory:
            render_review_with_matching(Path(directory), evidence)
            page = (Path(directory) / 'index.html').read_text(encoding='utf-8')
        self.assertIn('E · BVE: alvo vocal + instrumental (papéis não validados)', page)
        self.assertIn('não executa o rebalance BVE do UVR GUI', page)
        self.assertIn('não classifica os papéis de backing e lead', page)

    def test_bve_review_page_separates_difference_component_from_instrumental_candidates(self):
        region = {'start': 11, 'end': 14, 'intent': 'preserve-backing-response'}
        evidence = {
            'review': {'regions': [region]},
            'composition': {'strategy': 'bve-reduced-mixture-input',
                            'lead_difference_candidate_path': 'bve-difference.wav'},
            'excerpts': [{'region': region, 'candidate': 'F-BVE-reduced-mixture',
                          'path': '/tmp/final.wav'}],
        }
        with tempfile.TemporaryDirectory() as directory:
            render_review_with_matching(Path(directory), evidence)
            page = (Path(directory) / 'index.html').read_text(encoding='utf-8')
        self.assertIn('Componente diagnóstico', page)
        self.assertIn('Diferença BVE − vocal mestre', page)
        self.assertIn('não é a saída instrumental', page)
        self.assertIn('bve-difference.wav', page)

    def test_existing_report_upgrade_checks_raw_hashes_and_records_derivatives(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'report'
            report.mkdir()
            region = {'start': 11, 'end': 14, 'intent': 'preserve-backing-response'}
            excerpts = []
            for candidate, amplitude in (('A-original', .35), ('D-test', .55)):
                source = report / f'{candidate}.wav'
                self._write_tone(source, amplitude)
                excerpts.append({'candidate': candidate, 'region': region,
                                 'path': str(source), 'sha256': digest(source)})
            write_json(report / 'comparison.json', {
                'schema': 'krk.separation-comparison/v1',
                'review': {'regions': [region]},
                'excerpts': excerpts,
            })

            evidence = match_existing_report(report)

            self.assertEqual(len(evidence['level_matched_excerpts']), 2)
            self.assertFalse(evidence['level_matching']['raw_excerpts_modified'])
            self.assertEqual(read_json(report / 'comparison.json')['level_matching'],
                             evidence['level_matching'])
            self.assertTrue((report / 'index.html').is_file())
            self.assertEqual([digest(Path(item['path'])) for item in excerpts],
                             [item['sha256'] for item in excerpts])
