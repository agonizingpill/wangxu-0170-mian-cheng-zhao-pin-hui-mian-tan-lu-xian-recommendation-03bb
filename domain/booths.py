"""面谈展位的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class BoothsRecord:
    stall: str
    track: str
    abilities: list
    xpos: int
    ypos: int
    duration: int
    closes: int
    rev: int

    identity = 'stall'
    schema = """
CREATE TABLE IF NOT EXISTS "booths" (
    "stall" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("stall")) > 0),
    "track" TEXT NOT NULL CHECK(length(trim("track")) > 0),
    "abilities" TEXT NOT NULL CHECK(json_valid("abilities") AND json_type("abilities") = 'array'),
    "xpos" INTEGER NOT NULL,
    "ypos" INTEGER NOT NULL,
    "duration" INTEGER NOT NULL,
    "closes" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "booths_track" ON "booths"("track", "stall");
"""

    def __post_init__(self):
        self.stall = check('stall', self.stall, str)
        self.track = check('track', self.track, str)
        self.abilities = check('abilities', self.abilities, list)
        self.xpos = check('xpos', self.xpos, int)
        self.ypos = check('ypos', self.ypos, int)
        self.duration = check('duration', self.duration, int)
        self.closes = check('closes', self.closes, int)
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
            self.track,
            encode(self.abilities),
            self.xpos,
            self.ypos,
            self.duration,
            self.closes,
            self.rev,
        )
        db.execute('''
            INSERT INTO "booths" ("stall", "track", "abilities", "xpos", "ypos", "duration", "closes", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("stall") DO UPDATE SET
                "track" = excluded."track",
                "abilities" = excluded."abilities",
                "xpos" = excluded."xpos",
                "ypos" = excluded."ypos",
                "duration" = excluded."duration",
                "closes" = excluded."closes",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            stall=row['stall'],
            track=row['track'],
            abilities=decode(row['abilities']),
            xpos=row['xpos'],
            ypos=row['ypos'],
            duration=row['duration'],
            closes=row['closes'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "booths" WHERE "stall" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "booths" ORDER BY "stall"')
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
        source = ' FROM "booths" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "stall" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
