"""Deterministic melody-contract regressions; no model or audio inference.

Proposed pure boundary: krk_lab.pitch.normalize_frame(raw, detector, policy)
and frame_eligible(frame). Native detector confidence is diagnostic data;
eligibility is a separately versioned decision. Fixture thresholds below define
test behavior only and are not musical calibration or approval evidence.
"""
import copy
import importlib
import json
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from krk_lab.evaluation import validate_prediction
from krk_lab.worker import melody


CONTRACT = 'krk.pitch-frame/v2'
POLICY = {'version': 'fixture-policy-1',
          'pyin': {'min_native_confidence': None},
          'torchcrepe': {'min_native_confidence': .5}}


def v2_frame(**changes):
    return {'contract': CONTRACT, 't': .01, 'f0': 440.,
            'native_confidence': .12, 'voiced': True, 'eligible': True,
            'detector': 'pyin', 'policy_version': POLICY['version'], **changes}


class PitchContractTests(unittest.TestCase):
    def pitch_api(self):
        try:
            module = importlib.import_module('krk_lab.pitch')
        except ModuleNotFoundError as error:
            if error.name != 'krk_lab.pitch':
                raise
            self.fail('Missing pure krk_lab.pitch boundary for versioned detector eligibility')
        self.assertTrue(callable(getattr(module, 'normalize_frame', None)),
                        'normalize_frame(raw, detector, policy) must normalize native outputs')
        self.assertTrue(callable(getattr(module, 'frame_eligible', None)),
                        'frame_eligible(frame) must support versioned and legacy frames')
        return module

    def test_detectors_use_their_own_criteria_without_rewriting_native_confidence(self):
        api = self.pitch_api()
        raw = {'t': .01, 'f0': 440., 'native_confidence': .12, 'voiced': True}
        before = copy.deepcopy(raw)

        pyin = api.normalize_frame(raw, 'pyin', POLICY)
        crepe = api.normalize_frame(raw, 'torchcrepe', POLICY)

        self.assertTrue(pyin['eligible'], 'pYIN already supplies a temporal voiced decision')
        self.assertFalse(crepe['eligible'], 'torchcrepe must meet its configured periodicity threshold')
        for detector, frame in [('pyin', pyin), ('torchcrepe', crepe)]:
            self.assertEqual(frame['contract'], CONTRACT)
            self.assertEqual(frame['detector'], detector)
            self.assertEqual(frame['policy_version'], POLICY['version'])
            self.assertEqual(frame['native_confidence'], .12)
            self.assertTrue(frame['voiced'])
        self.assertEqual(raw, before)

    def test_torchcrepe_threshold_is_configured_versioned_and_inclusive(self):
        api = self.pitch_api()
        raw = {'t': 1., 'f0': 220., 'native_confidence': .5, 'voiced': True}
        self.assertTrue(api.normalize_frame(raw, 'torchcrepe', POLICY)['eligible'])
        stricter = copy.deepcopy(POLICY)
        stricter['version'] = 'fixture-policy-2'
        stricter['torchcrepe']['min_native_confidence'] = .6
        frame = api.normalize_frame(raw, 'torchcrepe', stricter)
        self.assertFalse(frame['eligible'])
        self.assertEqual(frame['policy_version'], 'fixture-policy-2')
        self.assertEqual(frame['native_confidence'], .5)

    def test_silence_is_ineligible_even_when_detector_returns_a_pitch_and_high_confidence(self):
        api = self.pitch_api()
        for detector in ('pyin', 'torchcrepe'):
            with self.subTest(detector=detector):
                frame = api.normalize_frame({'t': .01, 'f0': 440.,
                    'native_confidence': .99, 'voiced': False}, detector, POLICY)
                self.assertFalse(frame['voiced'])
                self.assertFalse(frame['eligible'])
                self.assertFalse(api.frame_eligible(frame))

    def test_invalid_native_values_never_become_eligible_or_nonfinite_json(self):
        api = self.pitch_api()
        invalid = [('f0', value) for value in (None, math.nan, math.inf, -math.inf, 0, -440)]
        invalid += [('native_confidence', value) for value in (None, math.nan, math.inf, -.1, 1.1)]
        for detector in ('pyin', 'torchcrepe'):
            for field, value in invalid:
                with self.subTest(detector=detector, field=field, value=value):
                    raw = {'t': .01, 'f0': 440., 'native_confidence': .9, 'voiced': True}
                    raw[field] = value
                    frame = api.normalize_frame(raw, detector, POLICY)
                    self.assertFalse(frame['eligible'])
                    self.assertFalse(api.frame_eligible(frame))
                    json.dumps(frame, allow_nan=False)

    def test_invalid_time_and_unknown_policy_are_errors_not_implicit_defaults(self):
        api = self.pitch_api()
        for t in (math.nan, math.inf, -1):
            with self.subTest(t=t), self.assertRaises(ValueError):
                api.normalize_frame({'t': t, 'f0': 440., 'native_confidence': .9,
                                     'voiced': True}, 'pyin', POLICY)
        with self.assertRaises(ValueError):
            api.normalize_frame({'t': 0., 'f0': 440., 'native_confidence': .9,
                                 'voiced': True}, 'unknown-detector', POLICY)
        unversioned = {key: value for key, value in POLICY.items() if key != 'version'}
        with self.assertRaises(ValueError):
            api.normalize_frame({'t': 0., 'f0': 440., 'native_confidence': .9,
                                 'voiced': True}, 'pyin', unversioned)

    def test_v2_eligibility_is_not_overridden_by_legacy_or_native_confidence(self):
        api = self.pitch_api()
        self.assertTrue(api.frame_eligible(v2_frame(confidence=.12)))
        self.assertFalse(api.frame_eligible(v2_frame(eligible=False,
                                                   native_confidence=.99, confidence=.99)))
        for change in ({'f0': None}, {'f0': math.nan}, {'voiced': False},
                       {'native_confidence': math.inf}, {'eligible': 'true'},
                       {'contract': 'krk.pitch-frame/v999'}):
            with self.subTest(change=change):
                self.assertFalse(api.frame_eligible(v2_frame(**change)))

    def test_legacy_frames_keep_their_old_threshold_without_becoming_v2(self):
        api = self.pitch_api()
        for frame, expected in [({'t': 1., 'f0': 440., 'confidence': .5}, True),
                                ({'t': 1., 'f0': 440., 'confidence': .49}, False),
                                ({'t': 1., 'f0': None, 'confidence': 1.}, False),
                                ({'t': 1., 'f0': 440., 'confidence': math.nan}, False)]:
            with self.subTest(frame=frame):
                original = copy.deepcopy(frame)
                self.assertEqual(api.frame_eligible(frame), expected)
                self.assertEqual(frame.keys(), original.keys())

    def test_prediction_validator_accepts_v2_without_an_ambiguous_confidence_alias(self):
        # The caller intentionally supplies no legacy 'confidence' field.
        validate_prediction({'melody': [v2_frame()]}, 1.)

    def test_prediction_validator_rejects_contradictory_v2_eligibility(self):
        # Include a legacy alias so the pre-v2 validator's blind spot is visible.
        for change in ({'voiced': False}, {'f0': None}, {'eligible': 'true'},
                       {'native_confidence': math.nan}, {'policy_version': ''},
                       {'contract': 'krk.pitch-frame/v999'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_prediction({'melody': [v2_frame(confidence=.9, **change)]}, 1.)

    def test_prediction_validator_continues_accepting_existing_legacy_frames(self):
        validate_prediction({'melody': [{'t': 0., 'f0': 440., 'confidence': .8},
                                        {'t': .01, 'f0': None, 'confidence': 0.}]}, 1.)

    def test_pyin_worker_publishes_separate_native_voicing_and_eligibility(self):
        # Only the detector boundary is a fixture. No librosa/numpy/model imports
        # or audio decoding occur; production worker serialization is exercised.
        fake_librosa = SimpleNamespace(pyin=lambda *args, **kwargs:
            ([440., 440., math.nan], [True, False, False], [.12, .99, 0.]))
        fake_numpy = SimpleNamespace(nan=math.nan, isfinite=math.isfinite)
        config = {'chunk_seconds': 30, 'pitch': {'detector': 'pyin',
            'fmin': 65.4, 'fmax': 1396.9, 'sample_rate': 16000,
            'hop_length': 160, 'eligibility': POLICY}}
        with patch.dict('sys.modules', {'librosa': fake_librosa, 'numpy': fake_numpy}), \
             patch('krk_lab.worker.audio_array', return_value=[0.] * 480):
            result = melody({'audio': 'detector-output-fixture.wav', 'config': config})
        first, silent, absent = result['melody']
        self.assertIs(first.get('eligible'), True)
        self.assertEqual(first.get('native_confidence'), .12)
        self.assertIs(first.get('voiced'), True)
        self.assertEqual(first.get('contract'), CONTRACT)
        self.assertEqual(first.get('policy_version'), POLICY['version'])
        self.assertIs(silent.get('eligible'), False)
        self.assertIs(absent.get('eligible'), False)
        self.assertEqual(result.get('melody_contract'), 'krk.melody/v1')
        self.assertIsInstance(result.get('melody_events'), list)
        self.assertIn('melody_event_count', result['metrics'])
        json.dumps(result, allow_nan=False)


if __name__ == '__main__':
    unittest.main()
