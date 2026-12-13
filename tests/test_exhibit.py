from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_exhibit_outcome(self):
        self.before(1)
        result = run(self.path, 'exhibit', {'stall': 'A', 'track': '数据', 'abilities': ['SQL'], 'xpos': 50, 'ypos': 0, 'duration': 5, 'closes': 90})
        for column, expected in {'duration': 5}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'booths', 'A'))

    def test_booths_filter(self):
        self.before(2)
        items = query(self.path, 'booths', criteria={'stall': 'A'})
        self.assertEqual(1, items['total'])
        self.assertEqual('A', items['items'][0]['stall'])

    def test_exhibit_idempotent_retry(self):
        self.before(1)
        body = {'stall': 'A', 'track': '数据', 'abilities': ['SQL'], 'xpos': 50, 'ypos': 0, 'duration': 5, 'closes': 90}
        result = run(self.path, 'exhibit', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'exhibit', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_exhibit_stale_write(self):
        self.before(2)
        self.denied('exhibit', {'stall': 'A', 'track': '数据', 'abilities': ['SQL'], 'xpos': 50, 'ypos': 0, 'duration': 5, 'closes': 90}, 'outdated', expected=0)

    def test_booths_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'booths', 'A')
        versions = query(self.path, 'booths', 'A', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_stall(self):
        self.before(1)
        body = {'stall': 'A', 'track': '数据', 'abilities': ['SQL'], 'xpos': 50, 'ypos': 0, 'duration': 5, 'closes': 90}
        del body['stall']
        self.denied('exhibit', body, 'missing')

    def test_stall_moved_after_2(self):
        self.before(2)
        self.denied('exhibit', {'stall': 'A', 'track': '数据', 'abilities': ['SQL'], 'xpos': 0, 'ypos': 0, 'duration': 5, 'closes': 90}, 'stall_moved')

    def test_track_changed_after_2(self):
        self.before(2)
        self.denied('exhibit', {'stall': 'A', 'track': '开发', 'abilities': ['Python'], 'xpos': 50, 'ypos': 0, 'duration': 5, 'closes': 90}, 'track_changed')
