import os, secrets, hashlib
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import (
    delete,
    Column,
    String,
    Integer,
    JSON,
    ForeignKey,
    LargeBinary,
    create_engine,
    event,
)
from sqlalchemy.orm import declarative_base, sessionmaker
from argon2 import PasswordHasher

load_dotenv()
demo = os.getenv("SIM_MODE", "demo") == "demo"
Path("data").mkdir(exist_ok=True)
url = (
    os.getenv("SIM_DEMO_DB", "sqlite:///data/demo.db")
    if demo
    else os.environ["DATABASE_URL"]
)
base = os.getenv("SIM_BASE", "http://localhost:" + os.getenv("PORT", "8000")).rstrip(
    "/"
)
if not demo and (
    not base.startswith("https://") or not url.startswith("postgresql+psycopg:")
):
    raise RuntimeError("Exigidos HTTPS e PostgreSQL para operação")
engine = create_engine(url)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def fk(c, _):
        c.isolation_level = None
        c.execute("PRAGMA foreign_keys=ON")

    @event.listens_for(engine, "begin")
    def begin(conn):
        conn.exec_driver_sql("BEGIN")


DB = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()
ph = PasswordHasher()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def token():
    return secrets.token_urlsafe(24)


def digest(v):
    return hashlib.sha256(v.encode()).hexdigest()


class Record(Base):
    __tablename__ = "records"
    id = Column(String, primary_key=True)
    kind = Column(String, index=True, nullable=False)
    body = Column(JSON, nullable=False)
    unique_key = Column(String, unique=True)
    serial = Column(String, unique=True)
    qr = Column(String, unique=True)
    password = Column(String)
    author = Column(String)
    created = Column(String, default=now)
    updated = Column(String, default=now, onupdate=now)
    version = Column(Integer, nullable=False)
    __mapper_args__ = {"version_id_col": version}


class Link(Base):
    __tablename__ = "links"
    source = Column(ForeignKey("records.id"), primary_key=True)
    field = Column(String, primary_key=True)
    target = Column(ForeignKey("records.id"), nullable=False, index=True)


class File(Base):
    __tablename__ = "files"
    id = Column(String, primary_key=True, default=token)
    owner = Column(ForeignKey("records.id"), index=True)
    field = Column(String)
    mime = Column(String)
    content = Column(LargeBinary)


class Session(Base):
    __tablename__ = "sessions"
    key = Column(String, primary_key=True)
    user = Column(ForeignKey("records.id"))
    expires = Column(Integer)
    version = Column(Integer)


class Receipt(Base):
    __tablename__ = "receipts"
    key = Column(String, primary_key=True)
    result = Column(JSON)


class Audit(Base):
    __tablename__ = "audit"
    id = Column(String, primary_key=True, default=token)
    who = Column(ForeignKey("records.id"))
    at = Column(String, default=now)
    subject = Column(ForeignKey("records.id"), index=True)
    action = Column(String)
    before = Column(JSON)
    after = Column(JSON)
    reason = Column(String)


def key(kind):
    return (
        {
            "Inventário": "SIM",
            "Chamados": "SOL",
            "Etiquetas": "QR",
            "Manutenções": "MAN",
            "Transferências": "TR",
        }.get(kind, kind[:3].upper())
        + "-"
        + secrets.token_hex(5).upper()
    )


def audit(s, u, r, action, old=None, reason=""):
    s.add(
        Audit(
            who=u.id,
            subject=r.id,
            action=action,
            before=old,
            after=r.body if old is not None else None,
            reason=reason,
        )
    )


def links(s, r):
    from schema import forms

    s.flush()
    s.execute(delete(Link).where(Link.source == r.id, ~Link.field.like("previsto:%")))
    for f, d in forms[r.kind].items():
        if str(d["type"]).startswith("@") and r.body.get(f):
            s.merge(Link(source=r.id, field=f, target=r.body[f]))


def seed():
    from schema import ADMIN

    with DB.begin() as s:
        if s.query(Record).count():
            if not demo:
                u = s.query(Record).filter_by(unique_key="login:admin").first()
                if u:
                    from argon2.exceptions import VerifyMismatchError

                    try:
                        ph.verify(u.password, "Demo-SIM-2026")
                    except VerifyMismatchError:
                        pass
                    else:
                        raise RuntimeError("Credencial de demonstração proibida")
            return
        if not demo and len(os.getenv("ADMIN_PASSWORD", "")) < 14:
            raise RuntimeError("Configure ADMIN_PASSWORD (14+ caracteres)")

        def add(k, b, unique=None, qr=None, idx=None):
            r = Record(
                id=idx or key(k),
                kind=k,
                body=b,
                author="Sistema",
                unique_key=unique,
                qr=qr,
            )
            s.add(r)
            links(s, r)
            return r

        admin = add(
            "Usuários",
            dict(Nome="Administrador", Login="admin", Perfil=ADMIN, Ativo="Sim"),
            "login:admin",
        )
        admin.password = ph.hash(
            "Demo-SIM-2026" if demo else os.environ["ADMIN_PASSWORD"]
        )
        if not demo:
            return
        sites = []
        models = []
        for i, (m, n, c) in enumerate(
            [
                ("Kärcher", "BD 50/50", "Lavadora de piso"),
                ("WAP", "GTW 20", "Aspirador"),
                ("Stihl", "FS 55", "Roçadeira"),
                ("Nilfisk", "SW250", "Varredeira"),
                ("IPC", "EA 410", "Enceradeira"),
                ("Makita", "UB1103", "Soprador"),
            ]
        ):
            brand = add("Fabricantes", dict(Nome=m))
            category = add("Categorias", dict(Nome=c))
            models.append(
                add("Modelos", dict(Nome=n, Fabricante=brand.id, Categoria=category.id))
            )
            customer = add(
                "Clientes",
                dict(
                    Nome=[
                        "Horizonte",
                        "Vila Verde",
                        "Alameda",
                        "Parque Sul",
                        "Meridiano",
                        "Arco Norte",
                    ][i]
                ),
            )
            branch = add(
                "Filiais",
                dict(
                    Nome=[
                        "São Paulo",
                        "Campinas",
                        "Santos",
                        "Curitiba",
                        "Rio de Janeiro",
                        "Osasco",
                    ][i]
                ),
            )
            contract = add(
                "Contratos",
                dict(Nome=f"CT-00{i + 1}", Cliente=customer.id, Filial=branch.id),
            )
            sites.append(
                add(
                    "Postos",
                    dict(
                        Nome=[
                            "Centro logístico",
                            "Unidade Norte",
                            "Terminal 3",
                            "Galpão Central",
                            "Torre B",
                            "Unidade Oeste",
                        ][i],
                        Contrato=contract.id,
                        Endereço=f"Rua Exemplo, {i + 1}",
                        CEP="00000-000",
                        Integração="Não",
                        Acesso="Portaria",
                    ),
                )
            )
        supplier = add("Fornecedores", dict(Nome="Oficina Exemplo"))
        expected = []
        for i in range(1, 121):
            site = sites[i % 6]
            model = models[(i // 6 + i) % 6]
            a = add(
                "Inventário",
                {
                    "Modelo": model.id,
                    "Posto": site.id,
                    "VOID": str(1400 + i).zfill(7) if i % 11 else "",
                    "Série": f"DEMO-{65300 + i}" if i % 9 else "",
                    "Validação da série": "Confirmada" if i % 9 else "Pendente",
                    "Status": "Em galpão"
                    if i % 6 == 3
                    else ["Reserva", "Em manutenção", "Aguardando peças"][i % 10]
                    if i % 10 < 3
                    else "Operacional",
                    "Aquisição": "18500.00",
                    "Substituição": "21000.00",
                },
                f"void:{1400 + i:07d}" if i % 11 else None,
                idx=f"SIM-{i:06d}",
            )
            if a.body["Série"]:
                a.serial = model.id + ":" + a.body["Série"].casefold()
            if site == sites[0]:
                expected.append(a.id)
            if i % 8:
                add(
                    "Etiquetas",
                    dict(
                        Equipamento=a.id,
                        Estado="Instalada",
                        Responsável="Equipe demo",
                        Lote="DEMO",
                    ),
                    qr=token(),
                )
            snap = dict(
                Equipamento=a.id,
                Posto=site.id,
                Endereço=site.body["Endereço"],
                Modelo=model.body["Nome"],
                VOID=a.body["VOID"],
                Série=a.body["Série"],
                Contrato=site.body["Contrato"],
            )
            if i <= 18:
                t = add(
                    "Chamados",
                    snap
                    | dict(
                        Tipo="Manutenção",
                        Descrição=[
                            "Baixa autonomia",
                            "Ruído durante operação",
                            "Inspeção do motor",
                            "Falha ao ligar",
                        ][i % 4],
                        Nome="Supervisão demo",
                        Origem="Demonstração",
                        Fila="Aguardando encaminhamento"
                        if i <= 7
                        else "Vinculado manualmente",
                        Situação="Aberto" if i <= 7 else "Concluído",
                    ),
                )
                if i > 7:
                    m = add(
                        "Manutenções",
                        snap
                        | dict(
                            Chamado=t.id,
                            Serviço="Revisão e limpeza",
                            Técnico="Equipe demo",
                            Resultado="Liberado",
                            Data=now()[:10],
                            Fornecedor=supplier.id,
                        ),
                    )
                    add(
                        "Custos",
                        snap
                        | {"Item único": f"DEMO-{i}"}
                        | dict(
                            Manutenção=m.id,
                            Descrição="Revisão",
                            Valor=str(i * 33),
                            Categoria="Mão de obra",
                            Competência=now()[:10],
                            Situação="Pago",
                        ),
                    )
            if i <= 4:
                add(
                    "Transferências",
                    snap
                    | dict(
                        Destino=sites[0].id,
                        Situação="Solicitada",
                        Motivo="Redistribuição",
                    ),
                )
        camp = add(
            "Campanhas",
            dict(
                Nome="Conferência Centro",
                Posto=sites[0].id,
                Esperados=expected,
                Situação="Aberta",
            ),
        )
        add(
            "Conferências",
            dict(
                Campanha=camp.id,
                Equipamento=expected[0],
                Posto=sites[0].id,
                Resultado="Encontrado",
            ),
        )
        add(
            "Divergências",
            dict(
                Campanha=camp.id,
                Equipamento=expected[1],
                Posto=sites[0].id,
                Descrição="VOID ausente",
                Situação="Pendente",
            ),
        )
