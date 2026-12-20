import unittest

from engine.streaming import LocalAgreement, StreamingASR, SAMPLE_RATE

SECOND = b'\0\0' * SAMPLE_RATE


class AgreementTests(unittest.TestCase):
    def test_two_passes_and_partial_revision(self):
        agreement = LocalAgreement()
        self.assertEqual(agreement.update('hello wor')['stable'], '')
        result = agreement.update('hello world')
        self.assertEqual(result['stable_delta'], 'hello')
        self.assertEqual(result['partial'], 'world')
        self.assertEqual(agreement.update('hello world again')['stable_delta'], 'world')

    def test_committed_conflict_is_explicit(self):
        agreement = LocalAgreement()
        agreement.update('hello world')
        agreement.update('hello world')
        conflict = agreement.update('goodbye world')
        self.assertTrue(conflict['conflict'])
        self.assertEqual(conflict['stable'], 'hello world')
        self.assertEqual(conflict['stable_delta'], '')
        self.assertEqual(agreement.update('hello world again')['stable_delta'], '')

    def test_empty_hypotheses(self):
        agreement = LocalAgreement()
        self.assertEqual(agreement.update('')['stable'], '')
        self.assertEqual(agreement.update('hello')['stable'], '')


class StreamTests(unittest.TestCase):
    def test_windows_are_bounded_and_finalized(self):
        sizes, events = [], []
        def transcribe(data):
            sizes.append(len(data))
            return 'hello world'
        stream = StreamingASR(transcribe, events.append, interval_seconds=1, max_seconds=2)
        stream.feed(SECOND * 2 + SECOND[:100])
        stream.finish()
        self.assertEqual(sizes, [len(SECOND), len(SECOND) * 2, 100])
        self.assertEqual([e['type'] for e in events], ['transcript.partial', 'transcript.final', 'transcript.final'])
        self.assertEqual(events[1]['stable_delta'], 'hello world')
        self.assertEqual(events[-1]['window'], 1)
        self.assertEqual(events[-1]['text'], 'hello world')

    def test_frame_boundaries_do_not_affect_interval(self):
        sizes, events = [], []
        stream = StreamingASR(lambda data: sizes.append(len(data)) or 'x', events.append)
        stream.feed(SECOND[:22])
        stream.feed(SECOND[22:])
        self.assertEqual(sizes, [len(SECOND)])
        stream.finish()
        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]['type'], 'transcript.final')
        self.assertEqual(events[-1]['stable'], '')
        self.assertEqual(sizes, [len(SECOND)])

    def test_odd_bytes_and_invalid_parameters(self):
        stream = StreamingASR(lambda _: '', lambda _: None)
        with self.assertRaises(ValueError):
            stream.feed(b'\0')
        with self.assertRaises(ValueError):
            StreamingASR(lambda _: '', lambda _: None, interval_seconds=2, max_seconds=1)

    def test_final_conflict_is_not_hidden(self):
        hypotheses = iter(['first', 'first', 'changed'])
        events = []
        stream = StreamingASR(lambda _: next(hypotheses), events.append, max_seconds=3)
        stream.feed(SECOND * 3)
        self.assertEqual(events[-1]['type'], 'transcript.final')
        self.assertTrue(events[-1]['conflict'])
        self.assertEqual(events[-1]['stable'], 'first')
        self.assertEqual(events[-1]['text'], 'changed')


if __name__ == '__main__':
    unittest.main()
