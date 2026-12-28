import unittest

from preparation import reference_text_decision


class LyricsReferencePolicyTests(unittest.TestCase):
    def test_exact_recording_reference_is_used_even_when_asr_disagrees(self):
        text, provenance = reference_text_decision('letra oficial', {
            'status': 'available', 'manifest': {'source_sha256': 'a' * 64}},
            {'source_sha256': 'a' * 64}, .92, .35)
        self.assertEqual(text, 'letra oficial')
        self.assertEqual(provenance['status'], 'candidate-mismatch')
        self.assertEqual(provenance['matching_error'], .92)

    def test_reference_for_another_recording_is_not_used(self):
        text, provenance = reference_text_decision('outra letra', {
            'status': 'available', 'manifest': {'source_sha256': 'b' * 64}},
            {'source_sha256': 'a' * 64}, .9, .35)
        self.assertIsNone(text)
        self.assertEqual(provenance['status'], 'incompatible')


if __name__ == '__main__':
    unittest.main()
