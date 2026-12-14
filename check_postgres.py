"""Executar somente com PostgreSQL descartável vazio e exclusivo para teste."""

import os, tempfile, io, sys
from pathlib import Path
from sqlalchemy import create_engine, inspect

url = os.environ["TEST_POSTGRES_URL"]
if (
    not url.startswith("postgresql+psycopg:")
    or inspect(create_engine(url)).get_table_names()
):
    sys.exit("Requer um banco PostgreSQL vazio.")
with tempfile.TemporaryDirectory() as directory:
    os.environ.update(
        SIM_MODE="demo",
        SIM_DEMO_DB="sqlite:///" + Path(directory, "sample.db").as_posix(),
        SIM_TOTP_ADMIN="",
    )
    from db import engine, seed, DB, Record, File
    from alembic import command
    from alembic.config import Config
    from maintenance import migrate
    from domain import save
    from PIL import Image
    from sqlalchemy.orm import Session

    command.upgrade(Config("alembic.ini"), "head")
    seed()
    with DB.begin() as s:
        rows = {r.id: r for r in s.query(Record)}
        u = next(r for r in rows.values() if r.kind == "Usuários")
        files = {}
        for i, k in enumerate(
            ["Equipamento completo", "Etiqueta do fabricante", "Item com problema"]
        ):
            b = io.BytesIO()
            Image.new("RGB", (80, 80), ["blue", "red", "green"][i]).save(b, "PNG")
            files[k] = b.getvalue()
        ticket = save(
            s,
            rows,
            u,
            "Chamados",
            dict(
                Equipamento="SIM-000001",
                Tipo="Manutenção",
                Nome="Teste",
                Telefone="11999999999",
                Descrição="Teste",
                Acesso="Portaria",
                Integração="Não",
            ),
            files,
        )
    import db

    dst = create_engine(url)
    db.engine = dst
    command.upgrade(Config("alembic.ini"), "head")
    migrate(engine, dst)
    with Session(dst) as s:
        assert s.query(File).filter_by(owner=ticket.id).count() == 3
        assert s.get(Record, ticket.id).body["Equipamento"] == "SIM-000001"
    engine.dispose()
    dst.dispose()
