import sys, webbrowser, threading, os, subprocess
from pathlib import Path
from datetime import datetime
from app import DB, Item, inv, fields, machine, engine, local, port, ph, secure
import uvicorn

if "backup" in sys.argv:
    path = Path("backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    if local:
        import sqlite3

        with (
            sqlite3.connect(engine.url.database) as src,
            sqlite3.connect(str(path) + ".db") as dst,
        ):
            src.backup(dst)
            if dst.execute("pragma integrity_check").fetchone() != ("ok",):
                raise RuntimeError("Cópia inválida")
    else:
        url = engine.url
        subprocess.run(
            ["pg_dump", "-Fc", "-f", str(path) + ".dump", url.database],
            env=dict(
                os.environ,
                PGHOST=url.host or "localhost",
                PGPORT=str(url.port or 5432),
                PGUSER=url.username or "",
                PGPASSWORD=url.password or "",
            ),
            check=True,
        )
    print("Backup concluído", path)
    sys.exit()
with DB.begin() as s:
    if (secure or not local) and not s.get(Item, "admin"):
        pwd = os.environ["SIM_INITIAL_PASSWORD"]
        if len(pwd) < 12:
            raise ValueError("Configure senha inicial segura")
        s.add(
            Item(
                id="admin",
                kind="user",
                ref="login:admin",
                data=dict(login="admin", password=ph.hash(pwd)),
            )
        )
    if local and "demo" in sys.argv and not s.query(Item).filter_by(kind=inv).first():
        for i in range(1, 13):
            brand, model, kind = [
                ("Kärcher", "BD 50", "Lavadora"),
                ("WAP", "GTW 20", "Aspirador"),
                ("IPC", "EA 410", "Enceradeira"),
            ][i % 3]
            s.add(
                machine(
                    dict(
                        zip(
                            fields[inv],
                            [
                                str(i).zfill(6),
                                str(150 + i).zfill(8),
                                brand,
                                model,
                                kind,
                                "Cliente fictício " + str(i % 3 + 1),
                                "São Paulo",
                                "Unidade " + str(i),
                                "Rua Exemplo, " + str(i),
                                "00000-000",
                                "Operacional" if i % 4 else "Em manutenção",
                                "Demonstração",
                            ],
                        )
                    )
                )
            )
if "browser" in sys.argv:
    threading.Timer(2, webbrowser.open, args=[f"http://localhost:{port}"]).start()
uvicorn.run("app:app", host="127.0.0.1", port=port, access_log=False)
