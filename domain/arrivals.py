"""面谈签到的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ArrivalsRecord:
    slip: str
    walk: str
    stall: str
    minute: int
    person: str
    depart: int
    rev: int

    identity = 'slip'
    schema = """
CREATE TABLE IF NOT EXISTS "arrivals" (
    "slip" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("slip")) > 0),
    "walk" TEXT NOT NULL CHECK(length(trim("walk")) > 0),
    "stall" TEXT NOT NULL CHECK(length(trim("stall")) > 0),
    "minute" INTEGER NOT NULL,
    "person" TEXT NOT NULL CHECK(length(trim("person")) > 0),
    "depart" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "arrivals_walk" ON "arrivals"("walk", "slip");
CREATE INDEX IF NOT EXISTS "arrivals_stall" ON "arrivals"("stall", "slip");
"""

    def __post_init__(self):
        self.slip = check('slip', self.slip, str)
        self.walk = check('walk', self.walk, str)
        self.stall = check('stall', self.stall, str)
        self.minute = check('minute', self.minute, int)
        self.person = check('person', self.person, str)
        self.depart = check('depart', self.depart, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.slip, 'different_record')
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
            self.slip,
            self.walk,
            self.stall,
            self.minute,
            self.person,
            self.depart,
            self.rev,
        )
        db.execute('''
            INSERT INTO "arrivals" ("slip", "walk", "stall", "minute", "person", "depart", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("slip") DO UPDATE SET
                "walk" = excluded."walk",
                "stall" = excluded."stall",
                "minute" = excluded."minute",
                "person" = excluded."person",
                "depart" = excluded."depart",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            slip=row['slip'],
            walk=row['walk'],
            stall=row['stall'],
            minute=row['minute'],
            person=row['person'],
            depart=row['depart'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "arrivals" WHERE "slip" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "arrivals" ORDER BY "slip"')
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
        source = ' FROM "arrivals" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "slip" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
