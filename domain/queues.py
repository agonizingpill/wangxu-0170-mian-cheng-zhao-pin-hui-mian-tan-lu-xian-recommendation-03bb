"""现场排队的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class QueuesRecord:
    stall: str
    waiting: int
    vacancies: int
    stamp: int
    delay: int
    rev: int

    identity = 'stall'
    schema = """
CREATE TABLE IF NOT EXISTS "queues" (
    "stall" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("stall")) > 0),
    "waiting" INTEGER NOT NULL,
    "vacancies" INTEGER NOT NULL,
    "stamp" INTEGER NOT NULL,
    "delay" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.stall = check('stall', self.stall, str)
        self.waiting = check('waiting', self.waiting, int)
        self.vacancies = check('vacancies', self.vacancies, int)
        self.stamp = check('stamp', self.stamp, int)
        self.delay = check('delay', self.delay, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.stall, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.stall,
            self.waiting,
            self.vacancies,
            self.stamp,
            self.delay,
            self.rev,
        )
        db.execute('''
            INSERT INTO "queues" ("stall", "waiting", "vacancies", "stamp", "delay", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("stall") DO UPDATE SET
                "waiting" = excluded."waiting",
                "vacancies" = excluded."vacancies",
                "stamp" = excluded."stamp",
                "delay" = excluded."delay",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            stall=row['stall'],
            waiting=row['waiting'],
            vacancies=row['vacancies'],
            stamp=row['stamp'],
            delay=row['delay'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "queues" WHERE "stall" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "queues" ORDER BY "stall"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "queues" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "stall" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
