import unittest

import numpy as np

from krk_lab.vocal_phrases import refine_vocal_phrases


class VocalPhraseTests(unittest.TestCase):
    def test_removes_leak_in_a_complete_lead_phrase_and_preserves_response(self):
        rate = 8000
        time = np.arange(4 * rate) / rate
        instrumental = np.sin(2 * np.pi * 224 * time) * .16
        voice = np.sin(2 * np.pi * 530 * time) * .24
        vocal = voice * (((time >= .43) & (time < 1.08)) | ((time >= 1.23) & (time < 1.77))
                         | ((time >= 2.31) & (time < 3.13)))
        leak = np.where((time >= 1.25) & (time < 1.43), .95, .2)
        estimated_lead = vocal * (1 - leak) * (time < 2)
        base = instrumental + vocal - estimated_lead
        stereo = lambda x: np.column_stack((x, x)).astype(np.float32)

        cleaned, lead, phrases = refine_vocal_phrases(
            stereo(instrumental + vocal), stereo(base), stereo(estimated_lead), stereo(vocal), rate)

        removed = [item for item in phrases if item['decision'] == 'replace-lead']
        self.assertEqual(len(removed), 1)
        self.assertLess(removed[0]['start_sample'] / rate, .48)
        self.assertGreater(removed[0]['end_sample'] / rate, 1.70)
        syllable = (time >= 1.29) & (time < 1.39)
        self.assertLess(np.max(abs(cleaned[syllable, 0] - instrumental[syllable])), 1e-5)
        response = time >= 2.2
        np.testing.assert_array_equal(cleaned[response], stereo(base)[response])
        np.testing.assert_allclose(cleaned + lead, stereo(instrumental + vocal), atol=1e-6)

    def test_does_not_remove_an_ambiguous_vocal_or_move_an_empty_timeline(self):
        rate = 8000
        time = np.arange(2 * rate) / rate
        instrumental = .15 * np.cos(2 * np.pi * 191 * time)
        vocal = .22 * np.cos(2 * np.pi * 618 * time) * ((time > .4) & (time < 1.6))
        stereo = lambda x: np.column_stack((x, x)).astype(np.float32)
        base, lead = stereo(instrumental + .52 * vocal), stereo(.48 * vocal)
        for candidate in (stereo(vocal), stereo(0 * vocal)):
            cleaned, revised_lead, decisions = refine_vocal_phrases(base+lead, base, lead, candidate, rate)
            np.testing.assert_array_equal(base, cleaned)
            np.testing.assert_array_equal(lead, revised_lead)
            self.assertTrue(all(row['decision'] != 'replace-lead' for row in decisions))

    def test_sustained_role_change_protects_a_response_without_a_gap(self):
        rate = 8000
        time = np.arange(3 * rate) / rate
        music = .18 * np.cos(2 * np.pi * 195 * time)
        voice = .2 * np.cos(2 * np.pi * 521 * time) * ((time >= .2) & (time < 2.8))
        response = (time >= 1.19) & (time < 1.76)
        lead = voice * np.where(response, .20, .76)
        stereo = lambda x: np.column_stack((x, x)).astype(np.float32)
        base = stereo(music + voice - lead)

        instrumental, _, decisions = refine_vocal_phrases(
            stereo(music + voice), base, stereo(lead), stereo(voice), rate)

        np.testing.assert_array_equal(instrumental[response], base[response])
        for t in (.75, 2.31):
            sample = slice(round(t*rate), round((t+.09)*rate))
            np.testing.assert_allclose(instrumental[sample], stereo(music)[sample], atol=1e-6)
        self.assertEqual(sum(row['decision']=='replace-lead' for row in decisions),2)
