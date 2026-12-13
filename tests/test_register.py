from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_register_outcome(self):
        self.before(0)
        result = run(self.path, 'register', {'person': 'J', 'skills': ['SQL', 'Python'], 'tracks': ['数据', '开发'], 'pace': 50})
        for column, expected in {'pace': 50}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'candidates', 'J'))

    def test_candidates_filter(self):
        self.before(1)
        items = query(self.path, 'candidates', criteria={'person': 'J'})
        self.assertEqual(1, items['total'])
        self.assertEqual('J', items['items'][0]['person'])

    def test_register_idempotent_retry(self):
        self.before(0)
        body = {'person': 'J', 'skills': ['SQL', 'Python'], 'tracks': ['数据', '开发'], 'pace': 50}
        result = run(self.path, 'register', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'register', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_register_stale_write(self):
        self.before(1)
        self.denied('register', {'person': 'J', 'skills': ['SQL', 'Python'], 'tracks': ['数据', '开发'], 'pace': 50}, 'outdated', expected=0)

    def test_candidates_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'candidates', 'J')
        versions = query(self.path, 'candidates', 'J', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_person(self):
        self.before(0)
        body = {'person': 'J', 'skills': ['SQL', 'Python'], 'tracks': ['数据', '开发'], 'pace': 50}
        del body['person']
        self.denied('register', body, 'missing')

    def test_duplicate_track_after_1(self):
        self.before(1)
        self.denied('register', {'person': 'J', 'skills': ['SQL'], 'tracks': ['数据', '数据'], 'pace': 50}, 'duplicate_track')
