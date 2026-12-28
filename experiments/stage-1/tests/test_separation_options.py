import unittest
from krk_lab.worker import separation_options


class SeparationOptionsTests(unittest.TestCase):
    def test_existing_configuration_is_preserved(self):
        options = separation_options({})
        self.assertEqual(options['overlap'], .25)
        self.assertFalse(options['enable_denoise'])
        self.assertEqual(options['batch_size'], 1)

    def test_exploratory_settings_are_explicit_and_cpu_bounded(self):
        options = separation_options({'separation': {'overlap': .5, 'denoise': True}})
        self.assertEqual(options['overlap'], .5)
        self.assertTrue(options['enable_denoise'])
        self.assertEqual(options['segment_size'], 256)
        for invalid in [{'overlap': 1}, {'overlap': float('nan')}, {'denoise': 'yes'}]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                separation_options({'separation': invalid})
