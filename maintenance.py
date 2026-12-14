"""Backup de SQLite e cópia validada do esquema SIM atual para um destino vazio."""

import sqlite3, hashlib, os, sys, json
from pathlib import Path
from datetime import datetime, timezone
from sqlalchemy import create_engine, select, MetaData, Table
from db import Base, engine, Session


def verified(path):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as conn:
        if (
            conn.execute("pragma integrity_check").fetchone() != ("ok",)
            or conn.execute("pragma foreign_key_check").fetchall()
        ):
            raise ValueError("Falha de integridade")
        return conn.execute("select count(*) from records").fetchone()[0]


def backup(src, directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / datetime.now(timezone.utc).strftime("SIM-%Y%m%dT%H%M%S%f.db")
    with (
        sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True) as source,
        sqlite3.connect(path) as target,
    ):
        source.backup(target)
    n = verified(path)
    path.with_suffix(".sha256").write_text(
        hashlib.file_digest(path.open("rb"), "sha256").hexdigest()
    )
    print(path, n, "registros")
    return path


def restore(path, dest):
    if dest.exists():
        raise ValueError("O destino precisa ser novo")
    if (
        hashlib.file_digest(path.open("rb"), "sha256").hexdigest()
        != path.with_suffix(".sha256").read_text()
    ):
        raise ValueError("Checksum inválido")
    verified(path)
    with sqlite3.connect(path) as src, sqlite3.connect(dest) as out:
        src.backup(out)
        out.execute("delete from sessions")
    return verified(dest)


def fingerprint(row):
    return hashlib.sha256(
        json.dumps(
            dict(row), sort_keys=True, default=lambda v: hashlib.sha256(v).hexdigest()
        ).encode()
    ).digest()


def migrate(src, dst):
    with src.connect() as c, dst.begin() as d:
        for q in (c, d):
            version = Table("alembic_version", MetaData(), autoload_with=q)
            if q.scalar(select(version)) != "4a782fbdfeaf":
                raise ValueError("Versão incompatível")
        for t in Base.metadata.sorted_tables:
            if d.execute(select(t).limit(1)).first():
                raise ValueError("Destino ocupado")
            if t.name == Session.__tablename__:
                continue
            stmt = select(t).order_by(*t.primary_key.columns)
            hashes = set()
            for part in c.execute(stmt).mappings().partitions(100):
                d.execute(t.insert(), [dict(row) for row in part])
                hashes.update(map(fingerprint, part))
            if hashes != set(map(fingerprint, d.execute(stmt).mappings())):
                raise ValueError("Divergência em " + t.name)
            print(t.name, len(hashes))


if __name__ == "__main__":
    if sys.argv[1] == "backup" and engine.dialect.name == "sqlite":
        p = backup(Path(engine.url.database), Path("data/backups"))
        for old in sorted(p.parent.glob("SIM-*.db"))[
            : -max(1, int(os.getenv("SIM_KEEP", "14")))
        ]:
            if old.with_suffix(".sha256").exists():
                old.unlink()
                old.with_suffix(".sha256").unlink()
    elif sys.argv[1] == "restore":
        print(restore(Path(sys.argv[2]), Path(sys.argv[3])))
    elif sys.argv[1] == "migrate":
        if engine.dialect.name != "sqlite" or not os.environ[
            "EMPTY_POSTGRES_URL"
        ].startswith("postgresql+psycopg:"):
            raise ValueError("Use origem SQLite e destino PostgreSQL vazio")
        migrate(engine, create_engine(os.environ["EMPTY_POSTGRES_URL"]))
    else:
        raise SystemExit(
            "Use backup (SQLite), restore origem destino ou migrate. Para PostgreSQL use pg_dump."
        )
