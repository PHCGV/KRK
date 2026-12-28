import unittest

from online_text import candidates, choose, query_title


class OnlineText(unittest.TestCase):
    def test_title_and_duplicate_covers(self):
        self.assertEqual(query_title("【Ado】メーベル 歌ってみた"), "メーベル")
        row = {
            "id": 1,
            "trackName": "Test",
            "artistName": "Band",
            "duration": 180,
            "plainLyrics": "One two three\nFour five six",
        }
        group = candidates(
            [
                row,
                dict(row, id=2, plainLyrics="ONE two, three four five six!"),
                dict(row, id=3, instrumental=True),
            ],
            "Test",
            180,
            "en",
        )
        self.assertEqual(len(group), 1)
        self.assertEqual(choose([{"score": 0.92}]), "matched")
        self.assertEqual(choose([{"score": 0.92}, {"score": 0.89}]), "review")
        self.assertEqual(choose([{"score": 0.46}]), "unverified")
        self.assertEqual(choose([]), "unavailable")

    def test_offline_and_unmatched_sources_never_override_audio(self):
        from unittest.mock import patch

        from online_text import resolve

        job = {"title": "song", "language": "en", "duration": 10, "source_sha256": "ab"}
        with patch("online_text.search", side_effect=TimeoutError):
            text, info = resolve(job, {}, None)
            self.assertFalse(text)
            self.assertEqual(info["status"], "offline")

    def test_close_candidates_require_a_choice_and_wrong_timestamps_are_not_used(self):
        from unittest.mock import patch

        from online_text import resolve

        job = {"title": "song", "language": "en", "duration": 10, "source_sha256": "ab"}
        texts = ["one two three four five six", "one two three four five seven"]
        hits = [
            {
                "id": i + 1,
                "trackName": "song",
                "duration": 10,
                "artistName": "Singer",
                "syncedLyrics": "[00:08.00]" + t,
            }
            for i, t in enumerate(texts)
        ]
        asr = {"segments": [{"text": texts[0]}]}
        with (
            patch("online_text.search", return_value=hits),
            patch("singing_ctc.align", return_value=[{"start": 1, "confidence": 0.9}]),
        ):
            data, info = resolve(job, asr, lambda: ())
            self.assertFalse(data)
            self.assertEqual(info["status"], "review")
            hits.pop()
            data, info = resolve(job, asr, lambda: ())
            self.assertEqual(data, {"text": texts[0]})
            self.assertEqual(info["status"], "matched")
            self.assertFalse(info["manifest"]["authorized"])

    def test_more_complete_vocal_requires_agreeing_anchors(self):
        from singing_ctc import recover_tokens

        def row(times):
            return {
                "surface": "abcd",
                "start": min(t for t in times if t is not None),
                "end": 1.8,
                "confidence": 0.6,
                "tokens": [{"surface": s, "start": t} for s, t in zip("abcd", times)],
            }

        original = row([None, 1.0, 1.2, 1.5])
        rows = [original]
        recover_tokens(rows, [row([0.8, 1.0, 1.4, 1.5])], 2)
        self.assertIs(rows[0], original)
        recover_tokens(rows, [row([0.8, 1.0, 1.2, 1.5])], 2)
        self.assertEqual(rows[0]["start"], 0.8)


class ProviderSelection(unittest.TestCase):
    def test_local_sends_nothing(self):
        from unittest.mock import patch

        from online_text import resolve

        with (
            patch("online_text.search") as first,
            patch("online_text.secondary") as second,
        ):
            _, info = resolve(
                {
                    "title": "test",
                    "duration": 30,
                    "language": "en",
                    "lyrics_provider": "local",
                },
                {},
                None,
            )
            self.assertEqual(info["status"], "local")
            first.assert_not_called()
            second.assert_not_called()

    def test_secondary_after_timeout(self):
        from unittest.mock import patch

        from online_text import resolve

        job = {
            "title": "test",
            "artist": "A/B",
            "duration": 30,
            "language": "en",
            "source_sha256": "ab",
        }
        with (
            patch("online_text.search", side_effect=TimeoutError),
            patch("online_text.build_opener") as factory,
            patch("singing_ctc.align", return_value=[{"start": 1, "confidence": 1}]),
        ):
            factory.return_value.open.return_value.__enter__.return_value.read.return_value = b'{"lyrics":"One two three\\nFour five six"}'
            _, info = resolve(
                job, {"segments": [{"text": "One two three Four five six"}]}, lambda: ()
            )
            self.assertEqual(info["provider"], "lyrics.ovh")
            self.assertFalse(info["manifest"]["authorized"])
            self.assertEqual(
                info["manifest"]["source"], "https://api.lyrics.ovh/v1/A%2FB/test"
            )
