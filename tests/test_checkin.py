from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_checkin_outcome(self):
        self.before(7)
        result = run(self.path, 'checkin', {'slip': 'X', 'walk': 'W', 'stall': 'A', 'minute': 3})
        for column, expected in {'depart': 8}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'arrivals', 'X'))

    def test_arrivals_filter(self):
        self.before(8)
        items = query(self.path, 'arrivals', criteria={'slip': 'X'})
        self.assertEqual(1, items['total'])
        self.assertEqual('X', items['items'][0]['slip'])

    def test_checkin_idempotent_retry(self):
        self.before(7)
        body = {'slip': 'X', 'walk': 'W', 'stall': 'A', 'minute': 3}
        result = run(self.path, 'checkin', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'checkin', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_checkin_stale_write(self):
        self.before(8)
        self.denied('checkin', {'slip': 'X', 'walk': 'W', 'stall': 'A', 'minute': 3}, 'outdated', expected=0)

    def test_arrivals_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'arrivals', 'X')
        versions = query(self.path, 'arrivals', 'X', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_slip(self):
        self.before(7)
        body = {'slip': 'X', 'walk': 'W', 'stall': 'A', 'minute': 3}
        del body['slip']
        self.denied('checkin', body, 'missing')

    def test_missed_slot_after_6(self):
        self.before(6)
        self.denied('checkin', {'slip': 'Z', 'walk': 'W', 'stall': 'A', 'minute': 2}, 'missed_slot')

    def test_queue_expired_after_6(self):
        self.before(6)
        self.denied('checkin', {'slip': 'Z', 'walk': 'W', 'stall': 'A', 'minute': 35}, 'queue_expired')

    def test_stop_order_after_6(self):
        self.before(6)
        self.denied('checkin', {'slip': 'X', 'walk': 'W', 'stall': 'B', 'minute': 4}, 'stop_order')

    def test_reroute_after_9(self):
        self.before(9)
        self.denied('checkin', {'slip': 'Y', 'walk': 'W', 'stall': 'B', 'minute': 9}, 'reroute')
