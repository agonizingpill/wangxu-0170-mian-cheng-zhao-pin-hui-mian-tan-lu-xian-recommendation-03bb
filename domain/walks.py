"""限时路线的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class WalksRecord:
    walk: str
    person: str
    start_min: int
    finish_min: int
    stops: list
    payoff: int
    revisions: dict
    rev: int

    identity = 'walk'
    schema = """
CREATE TABLE IF NOT EXISTS "walks" (
    "walk" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("walk")) > 0),
    "person" TEXT NOT NULL CHECK(length(trim("person")) > 0),
    "start_min" INTEGER NOT NULL,
    "finish_min" INTEGER NOT NULL,
    "stops" TEXT NOT NULL CHECK(json_valid("stops") AND json_type("stops") = 'array'),
    "payoff" INTEGER NOT NULL,
    "revisions" TEXT NOT NULL CHECK(json_valid("revisions") AND json_type("revisions") = 'object'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "walks_person" ON "walks"("person", "walk");
"""

    def __post_init__(self):
        self.walk = check('walk', self.walk, str)
        self.person = check('person', self.person, str)
        self.start_min = check('start_min', self.start_min, int)
        self.finish_min = check('finish_min', self.finish_min, int)
        self.stops = check('stops', self.stops, list)
        self.payoff = check('payoff', self.payoff, int)
        self.revisions = check('revisions', self.revisions, dict)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.walk, 'different_record')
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
            self.walk,
            self.person,
            self.start_min,
            self.finish_min,
            encode(self.stops),
            self.payoff,
            encode(self.revisions),
            self.rev,
        )
        db.execute('''
            INSERT INTO "walks" ("walk", "person", "start_min", "finish_min", "stops", "payoff", "revisions", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("walk") DO UPDATE SET
                "person" = excluded."person",
                "start_min" = excluded."start_min",
                "finish_min" = excluded."finish_min",
                "stops" = excluded."stops",
                "payoff" = excluded."payoff",
                "revisions" = excluded."revisions",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            walk=row['walk'],
            person=row['person'],
            start_min=row['start_min'],
            finish_min=row['finish_min'],
            stops=decode(row['stops']),
            payoff=row['payoff'],
            revisions=decode(row['revisions']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "walks" WHERE "walk" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "walks" ORDER BY "walk"')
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
        source = ' FROM "walks" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "walk" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
