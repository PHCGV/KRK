import unittest

from online_text import candidates, choose, query_title


class OnlineText(unittest.TestCase):
    def test_title_and_duplicate_covers(self):
        self.assertEqual(query_title("【Ado】メーベル 歌ってみた"), "メーベル")
        row = dict(
            id=1,
            trackName="Test",
            artistName="Band",
            duration=180,
            plainLyrics="One two three\nFour five six",
        )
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
        self.assertEqual(choose([dict(score=0.92)]), "matched")
        self.assertEqual(choose([dict(score=0.92), dict(score=0.89)]), "review")
        self.assertEqual(choose([dict(score=0.46)]), "unverified")
        self.assertEqual(choose([]), "unavailable")

    def test_offline_and_unmatched_sources_never_override_audio(self):
        from unittest.mock import patch
        from online_text import resolve

        job = dict(title="song", language="en", duration=10, source_sha256="ab")
        with patch("online_text.search", side_effect=TimeoutError):
            text, info = resolve(job, {}, None)
            self.assertFalse(text)
            self.assertEqual(info["status"], "offline")

    def test_close_candidates_require_a_choice_and_wrong_timestamps_are_not_used(self):
        from unittest.mock import patch
        from online_text import resolve

        job = dict(title="song", language="en", duration=10, source_sha256="ab")
        texts = ["one two three four five six", "one two three four five seven"]
        hits = [
            dict(
                id=i + 1,
                trackName="song",
                duration=10,
                artistName="Singer",
                syncedLyrics="[00:08.00]" + t,
            )
            for i, t in enumerate(texts)
        ]
        asr = dict(segments=[{"text": texts[0]}])
        with (
            patch("online_text.search", return_value=hits),
            patch("singing_ctc.align", return_value=[dict(start=1, confidence=0.9)]),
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
            return dict(surface="abcd",start=min(t for t in times if t is not None),end=1.8,confidence=.6,
                        tokens=[dict(surface=s,start=t) for s,t in zip("abcd",times)])
        original=row([None,1.,1.2,1.5])
        rows=[original]
        recover_tokens(rows,[row([.8,1.,1.4,1.5])],2)
        self.assertIs(rows[0],original)
        recover_tokens(rows,[row([.8,1.,1.2,1.5])],2)
        self.assertEqual(rows[0]["start"],.8)
