from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_itinerary_outcome(self):
        self.before(5)
        result = run(self.path, 'itinerary', {'walk': 'W', 'person': 'J', 'start_min': 2, 'finish_min': 14})
        for column, expected in {'stops': ['A', 'B'], 'payoff': 23}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'walks', 'W'))

    def test_walks_filter(self):
        self.before(6)
        items = query(self.path, 'walks', criteria={'walk': 'W'})
        self.assertEqual(1, items['total'])
        self.assertEqual('W', items['items'][0]['walk'])

    def test_itinerary_idempotent_retry(self):
        self.before(5)
        body = {'walk': 'W', 'person': 'J', 'start_min': 2, 'finish_min': 14}
        result = run(self.path, 'itinerary', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'itinerary', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_itinerary_stale_write(self):
        self.before(6)
        self.denied('itinerary', {'walk': 'W', 'person': 'J', 'start_min': 2, 'finish_min': 14}, 'outdated', expected=0)

    def test_walks_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'walks', 'W')
        versions = query(self.path, 'walks', 'W', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_walk(self):
        self.before(5)
        body = {'walk': 'W', 'person': 'J', 'start_min': 2, 'finish_min': 14}
        del body['walk']
        self.denied('itinerary', body, 'missing')

    def test_busy_after_8(self):
        self.before(8)
        self.denied('itinerary', {'walk': 'Z', 'person': 'J', 'start_min': 6, 'finish_min': 60}, 'busy')

    def test_route_frozen_after_6(self):
        self.before(6)
        self.denied('itinerary', {'walk': 'W', 'person': 'J', 'start_min': 4, 'finish_min': 15}, 'route_frozen')
