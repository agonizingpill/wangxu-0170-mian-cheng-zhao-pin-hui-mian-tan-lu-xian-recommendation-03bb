from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_queueup_outcome(self):
        self.before(3)
        result = run(self.path, 'queueup', {'stall': 'A', 'waiting': 0, 'vacancies': 1, 'stamp': 1})
        for column, expected in {'delay': 0}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'queues', 'A'))

    def test_queues_filter(self):
        self.before(4)
        items = query(self.path, 'queues', criteria={'stall': 'A'})
        self.assertEqual(1, items['total'])
        self.assertEqual('A', items['items'][0]['stall'])

    def test_queueup_idempotent_retry(self):
        self.before(3)
        body = {'stall': 'A', 'waiting': 0, 'vacancies': 1, 'stamp': 1}
        result = run(self.path, 'queueup', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'queueup', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_queueup_stale_write(self):
        self.before(4)
        self.denied('queueup', {'stall': 'A', 'waiting': 0, 'vacancies': 1, 'stamp': 1}, 'outdated', expected=0)

    def test_queues_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'queues', 'A')
        versions = query(self.path, 'queues', 'A', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_stall(self):
        self.before(3)
        body = {'stall': 'A', 'waiting': 0, 'vacancies': 1, 'stamp': 1}
        del body['stall']
        self.denied('queueup', body, 'missing')

    def test_stale_count_after_4(self):
        self.before(4)
        self.denied('queueup', {'stall': 'A', 'waiting': 1, 'vacancies': 1, 'stamp': 1}, 'stale_count')
