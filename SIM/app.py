import os, io, time, secrets, hashlib, re, unicodedata
from datetime import date, datetime, timezone
from decimal import Decimal
from collections import defaultdict, deque
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import (
    Column,
    String,
    JSON,
    LargeBinary,
    ForeignKey,
    create_engine,
    event,
)
from sqlalchemy.orm import declarative_base, sessionmaker, defer
from sqlalchemy.exc import IntegrityError
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from PIL import Image, ImageOps
from pypdf import PdfReader
from openpyxl import Workbook, load_workbook
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
import qrcode, zipfile

load_dotenv(Path(".env"))
port = int(os.getenv("PORT", 8010))
base = os.getenv("SIM_URL", f"http://localhost:{port}").rstrip("/")
secure = base.startswith("https://")
integration = {
    "formulario": os.getenv("SIM_FORM_URL", ""),
    "bitrix": os.getenv("SIM_BITRIX_URL", ""),
}
engine = create_engine(os.getenv("SIM_DATABASE", "sqlite:///sim.db"))
local = engine.dialect.name == "sqlite"
if not local and not secure:
    raise RuntimeError("Configure SIM_URL com HTTPS")
if local:

    @event.listens_for(engine, "connect")
    def fk(c, _):
        c.execute("pragma foreign_keys=ON")


DB = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()


def token():
    return secrets.token_urlsafe(24)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class Item(Base):
    __tablename__ = "items"
    id = Column(String, primary_key=True)
    kind = Column(String, index=True)
    machine = Column(ForeignKey("items.id"), index=True)
    data = Column(JSON)
    code = Column(String, unique=True)
    serial = Column(String, unique=True)
    qr = Column(String, unique=True)
    ref = Column(String, unique=True)
    official = Column(String, unique=True)
    created = Column(String, default=now)


class File(Base):
    __tablename__ = "files"
    id = Column(String, primary_key=True, default=token)
    owner = Column(ForeignKey("items.id"))
    name = Column(String)
    content = Column(LargeBinary)


class Login(Base):
    __tablename__ = "sessions"
    id = Column(String, primary_key=True)
    user = Column(ForeignKey("items.id"))
    expires = Column(String)


Base.metadata.create_all(engine)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory="static"))
tpl = Jinja2Templates(directory="templates")
ph = PasswordHasher()
inv = "Inventário"
tickets = "Chamados"
hist = "Histórico de manutenção"
tags = "QR Codes e etiquetas"
config = "Configurações"
menu = ["Início", inv, tags, tickets, hist, config]
fields = {
    inv: "VOID|Número de série|Fabricante|Modelo|Maquinário|Cliente|Filial|Posto|Endereço|CEP|Status|Observações",
    tickets: "Nome|Telefone|Tipo|Descrição do problema|Responsável pela liberação de acesso|Necessita integração|Observações",
    hist: "Número do chamado|OS|Data|Problema relatado|Serviço realizado|Peças substituídas|Fornecedor ou técnico|Custo de peças|Custo de serviços|Outros custos|Observações",
}
fields = {k: v.split("|") for k, v in fields.items()}
options = {
    "Status": ["Operacional", "Em manutenção", "Reserva", "Em galpão", "Baixado"],
    "Tipo": ["Manutenção", "Insumos"],
    "Necessita integração": ["Sim", "Não"],
}
optional = [
    "VOID",
    "Número de série",
    "Observações",
    "Peças substituídas",
    "Número do chamado",
    "OS",
]
costs = fields[hist][7:10]


def money(v):
    return "R$ " + format(Decimal(v) / 100, ",.2f").translate(str.maketrans(",.", ".,"))


def norm(x):
    return (
        unicodedata.normalize("NFD", x.casefold())
        .encode("ascii", "ignore")
        .decode()
        .strip()
    )


def check(ok, msg, status=422):
    if not ok:
        raise HTTPException(status, msg)


def new(k, b, m=None, **kw):
    return Item(
        id={inv: "SIM", tickets: "SOL", hist: "MAN"}.get(k, "REG")
        + "-"
        + secrets.token_hex(5).upper(),
        kind=k,
        data=b,
        machine=m,
        **kw,
    )


def user(s, r):
    l = s.get(Login, hashlib.sha256(r.cookies.get("sim2", "").encode()).hexdigest())
    return s.get(Item, l.user) if l and float(l.expires) > time.time() else None


def audit(s, u, action, i):
    s.add(
        new(
            "audit",
            dict(Usuário=u.data["login"] if u else "QR", Ação=action, Registro=i),
        )
    )


def page(r, t, **ctx):
    return tpl.TemplateResponse(
        request=r,
        name=t + ".html",
        context=dict(
            menu=menu,
            fields=fields,
            options=options,
            optional=optional,
            costs=costs,
            money=money,
            inv=inv,
            hist=hist,
            tickets=tickets,
            tags=tags,
            config=config,
            logo=Path("static/logo.png").exists(),
            **ctx,
        ),
    )


def go(path="/"):
    return RedirectResponse(path, 303)


@app.exception_handler(HTTPException)
async def error(r, e):
    res = page(r, "error", message=e.detail)
    res.status_code = e.status_code
    return res


@app.exception_handler(IntegrityError)
async def duplicate(r, e):
    return await error(
        r,
        HTTPException(
            409, "Registro duplicado. Confira VOID, série, protocolo, OS ou usuário."
        ),
    )


hits = defaultdict(deque)


@app.middleware("http")
async def guard(r: Request, next):
    if r.method == "POST":
        if (
            r.headers.get("x-sim") != "1"
            or r.headers.get("sec-fetch-site") == "cross-site"
        ):
            return Response(status_code=403)
        if (
            not r.headers.get("content-length", "").isdigit()
            or int(r.headers["content-length"]) > 48000000
        ):
            return Response("Limite de 48 MB", 413)
        q = hits[r.client.host, r.url.path == "/login"]
        t = time.time()
        while q and q[0] < t - 60:
            q.popleft()
        if len(q) >= 20:
            return Response("Aguarde um minuto", 429)
        q.append(t)
    res = await next(r)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'",
        }
    )
    return res


def clean(k, f):
    b = {x: str(f.get(x, "")).strip() for x in fields[k]}
    for x, v in b.items():
        check(
            (v or x in optional)
            and len(v) <= 2000
            and (x not in options or v in options[x]),
            "Confira o campo " + x,
        )
    if k == tickets:
        check(
            re.fullmatch(r"\d{10,13}", re.sub(r"[ ()+-]", "", b["Telefone"])),
            "Informe telefone com DDD",
        )
    if k == hist:
        try:
            date.fromisoformat(b["Data"])
        except ValueError:
            check(False, "Data inválida")
        for x in costs:
            check(re.fullmatch(r"\d{1,10}([,.]\d{1,2})?", b[x]), "Valor inválido")
            b[x] = int(Decimal(b[x].replace(",", ".")) * 100)
        b["Total"] = sum(b[x] for x in costs)
    return b


def machine(b, a=None):
    a = a or new(inv, b, qr=token())
    a.created = now()
    a.data = b
    a.code = norm(b["VOID"]) or None
    a.serial = (
        norm(b["Fabricante"] + "|" + b["Número de série"])
        if b["Número de série"]
        else None
    )
    return a


def photos(a):
    p = ["Equipamento completo", "Etiqueta do fabricante", "Região do problema"]
    if "karcher" in norm(a.data["Fabricante"]):
        p.append("Etiqueta Kärcher")
    return p


def attachments(s, i, f, required):
    seen = set()
    for field in required + ["Foto", "PDF"]:
        file = f.get(field)
        if not getattr(file, "filename", None):
            check(field not in required, "Envie a foto de " + field)
            continue
        raw = file.file.read(8388609)
        check(len(raw) <= 8388608, "Máximo de 8 MB por arquivo")
        try:
            if field == "PDF":
                if (
                    not raw.startswith(b"%PDF-")
                    or any(
                        v in raw
                        for v in (b"/JS", b"/JavaScript", b"/Launch", b"/EmbeddedFile")
                    )
                    or not len(PdfReader(io.BytesIO(raw), strict=True).pages)
                ):
                    raise ValueError
                name = "Documento.pdf"
            else:
                im = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"])
                if im.width * im.height > 25000000:
                    raise ValueError
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((2000, 2000))
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=90)
                raw = buf.getvalue()
                name = field + ".jpg"
        except Exception:
            check(False, "Arquivo inválido em " + field)
        check(raw not in seen, "As fotos precisam ser diferentes")
        seen.add(raw)
        s.add(File(owner=i, name=name, content=raw))


def book(items):
    w = Workbook()
    ws = w.active
    ws.append(fields[inv])
    for r in items:
        ws.append([r.data[x] for x in fields[inv]])
        for c in ws[ws.max_row]:
            c.data_type = "s"
            c.number_format = "@"
    buf = io.BytesIO()
    w.save(buf)
    return Response(
        buf.getvalue(),
        headers={"Content-Disposition": "attachment; filename=inventario.xlsx"},
    )


def import_sheet(s, f):
    try:
        buf = io.BytesIO(f["planilha"].file.read())
        if sum(i.file_size for i in zipfile.ZipFile(buf).infolist()) > 30000000:
            raise ValueError
        ws = load_workbook(buf, read_only=True, keep_links=False).active
        if ws.max_row > 2001 or ws.max_column > 50:
            raise ValueError
        rows = list(ws)
    except Exception:
        check(False, "XLSX inválido ou acima de 2.000 registros")
    check(
        len(rows) > 1 and [c.value for c in rows[0]] == fields[inv],
        "Use os cabeçalhos do modelo e preencha ao menos uma linha",
    )
    for n, row in enumerate(rows[1:], 2):
        b = {}
        for x, c in zip(fields[inv], row):
            check(c.data_type != "f", "Fórmula na linha " + str(n))
            v = c.value
            if (
                x in ("VOID", "Número de série", "CEP")
                and v != None
                and not isinstance(v, str)
            ):
                check(
                    isinstance(v, int)
                    and re.fullmatch("0{1,50}", c.number_format or ""),
                    "Use texto para " + x + " na linha " + str(n),
                )
                v = str(v).zfill(len(c.number_format))
            b[x] = v if v != None else ""
        s.add(machine(clean(inv, b)))


def png(a):
    buf = io.BytesIO()
    qrcode.make(base + "/e/" + a.qr).save(buf, format="PNG")
    buf.seek(0)
    return buf


def labels(items):
    buf = io.BytesIO()
    p = Canvas(buf, pagesize=(595, 842))
    for j, a in enumerate(items):
        if j and j % 10 == 0:
            p.showPage()
        p.saveState()
        p.translate(18 + j % 2 * 282, 680 - (j // 2 % 5) * 164)
        p.setFillColor("#003580")
        p.rect(0, 121, 276, 24, stroke=0, fill=1)
        p.setFillColor("white")
        p.setFont("Helvetica-Bold", 11)
        p.drawString(10, 129, "SOUZA LIMA     /     SIM")
        p.drawImage(ImageReader(png(a)), 4, 21, 99, 99)
        p.setFillColor("#003580")
        for i, v in enumerate(
            [
                a.id,
                a.data["Fabricante"],
                a.data["Modelo"],
                "Série " + a.data["Número de série"],
                "VOID " + a.data["VOID"],
            ]
        ):
            p.setFont(
                "Helvetica-Bold",
                min(10, 160 / max(1, p.stringWidth(v, "Helvetica-Bold", 1))),
            )
            p.drawString(106, 103 - 17 * i, v)
        p.setFillColor("#ffca00")
        p.rect(0, 0, 276, 20, stroke=0, fill=1)
        p.setFillColor("#003580")
        p.setFont("Helvetica-Bold", 10)
        p.drawCentredString(138, 6, "ESCANEIE PARA ABRIR UM CHAMADO")
        p.restoreState()
    p.save()
    return Response(buf.getvalue(), media_type="application/pdf")


@app.get("/e/{qr}")
def public(qr: str, r: Request):
    with DB() as s:
        a = s.query(Item).filter_by(qr=qr).first()
        check(a, "Etiqueta inválida", 404)
        return page(r, "public", a=a, photos=photos(a), nonce=token())


@app.get("/")
def index(
    r: Request,
    p: int = 0,
    id: str = "",
    q: str = "",
    status: str = "",
    equip: str = "",
    de: str = "",
    ate: str = "",
    doc: str = "",
    ids: str = "",
):
    with DB() as s:
        u = user(s, r)
        if not u:
            return page(r, "login", first=not s.get(Item, "admin"))
        check(0 <= p < 6, "Página inválida")
        assets = {
            x.id: x
            for x in s.query(Item).filter_by(kind=inv).order_by(Item.created.desc())
        }
        if doc:
            if doc == "foto":
                f = s.get(File, id)
                check(f, "Arquivo indisponível", 404)
                return Response(
                    f.content,
                    media_type="image/jpeg"
                    if f.name.endswith(".jpg")
                    else "application/pdf",
                    headers={
                        "Content-Disposition": 'attachment; filename="SIM.'
                        + f.name.split(".")[-1]
                        + '"'
                    },
                )
            if doc == "png":
                check(id in assets, "Máquina inválida")
                return Response(
                    png(assets[id]).getvalue(),
                    media_type="image/png",
                    headers={"Content-Disposition": f'attachment; filename="{id}.png"'},
                )
            if doc == "pdf":
                chosen = [a for a in assets.values() if a.id in ids.split(",")]
                check(chosen, "Selecione ao menos uma máquina")
                return labels(chosen)
            if doc == "modelo":
                return book([])
        ts = s.query(Item).filter_by(kind=tickets).order_by(Item.created.desc()).all()
        hs = s.query(Item).filter_by(kind=hist).order_by(Item.created.desc()).all()
        data = ts if p == 3 else hs if p == 4 else list(assets.values())
        rows = [
            x
            for x in data
            if norm(q) in norm(x.id + str(x.data) + str(x.machine))
            and (not status or x.data.get("Status") == status)
            and (not equip or x.machine == equip)
            and (p != 4 or de <= x.data["Data"] <= (ate or "9999"))
        ]
        if doc == "excel":
            return book(rows)
        a = assets.get(id)
        stats = [
            len(assets),
            sum(bool(x.qr) for x in assets.values()),
            sum(not x.qr for x in assets.values()),
            len(ts),
            sum(x.data["Status"] == "Em manutenção" for x in assets.values()),
            money(sum(x.data["Total"] for x in hs)),
        ]
        files = defaultdict(list)
        for f in s.query(File).options(defer(File.content)):
            files[f.owner].append(f)
        return page(
            r,
            "admin",
            u=u,
            p=p,
            rows=rows,
            assets=assets,
            a=a,
            stats=stats,
            files=files,
            ts=ts,
            events=s.query(Item)
            .filter_by(kind="audit")
            .order_by(Item.created.desc())
            .limit(30)
            .all()
            if p == 5
            else [],
            params=r.query_params,
            base=base,
            integration=integration,
        )


@app.post("/{action}")
async def submit(action: str, r: Request):
    f = await r.form()
    with DB.begin() as s:
        u = user(s, r)
        if action == "login":
            login = f["login"].strip().casefold()
            pwd = f["senha"]
            if not s.get(Item, "admin"):
                check(
                    local
                    and not secure
                    and r.client.host in ("127.0.0.1", "::1", "testclient"),
                    "Configure administrador localmente",
                    403,
                )
                check(
                    login and len(pwd) >= 12,
                    "Escolha usuário e senha de pelo menos 12 caracteres",
                )
                s.add(
                    Item(
                        id="admin",
                        kind="user",
                        ref="login:" + login,
                        data=dict(login=login, password=ph.hash(pwd)),
                    )
                )
                s.flush()
            u = s.query(Item).filter_by(ref="login:" + login).first()
            try:
                check(
                    u and ph.verify(u.data["password"], pwd),
                    "Credenciais inválidas",
                    403,
                )
            except VerificationError:
                check(False, "Credenciais inválidas", 403)
            sid = token()
            s.add(
                Login(
                    id=hashlib.sha256(sid.encode()).hexdigest(),
                    user=u.id,
                    expires=str(time.time() + 28800),
                )
            )
            audit(s, u, "Entrada", u.id)
            res = go()
            res.set_cookie("sim2", sid, httponly=True, samesite="strict", secure=secure)
            return res
        if action == "solicitar":
            a = s.query(Item).filter_by(qr=f["qr"]).first()
            check(a, "Etiqueta inválida", 404)
            check(f.get("versao") == str(a.created), "Atualize o formulário")
            b = {
                k: v for k, v in a.data.items() if k not in ("Observações", "Status")
            } | clean(tickets, f)
            x = new(tickets, b, a.id, ref="sol:" + a.id + f["nonce"])
            s.add(x)
            s.flush()
            attachments(s, x.id, f, photos(a))
            audit(s, None, tickets, x.id)
            return page(r, "public", protocol=x.id)
        check(u, "Entre novamente", 403)
        if action == "sair":
            s.query(Login).filter_by(user=u.id).delete()
            res = go()
            res.delete_cookie("sim2")
            return res
        if action == "conta":
            check(u.id == "admin", "Somente administrador", 403)
            login = f["login"].strip().casefold()
            check(login and len(f["senha"]) >= 12, "Senha mínima de 12 caracteres")
            x = new(
                "user",
                dict(login=login, password=ph.hash(f["senha"])),
                ref="login:" + login,
            )
            p = 5
        elif action == "importar":
            import_sheet(s, f)
            audit(s, u, "Importação", "Excel")
            return go("/?p=1")
        elif action == "equipamento":
            a = s.get(Item, f["id"]) if f.get("id") else None
            check(not f.get("id") or a and a.kind == inv, "Equipamento inválido")
            x = machine(clean(inv, f), a)
            p = 1
        elif action == "vincular":
            x = s.get(Item, f["id"])
            check(
                x and x.kind == tickets and f["numero"].strip(),
                "Informe o número oficial",
            )
            x.official = f["numero"].strip()
            p = 3
        elif action == "manutencao":
            a = s.get(Item, f["equip"])
            check(a and a.kind == inv, "Máquina inválida")
            b = clean(hist, f)
            ref = b["OS"] or b["Número do chamado"]
            check(
                norm(ref), "Informe a OS ou o número do chamado para evitar duplicidade"
            )
            for previous in s.query(Item).filter_by(kind=hist, machine=a.id):
                old = previous.data
                if (
                    b["Número do chamado"]
                    and old["Número do chamado"] == b["Número do chamado"]
                    and (not old["OS"] or not b["OS"])
                ):
                    check(False, "Chamado já registrado sem distinção de OS", 409)
            x = new(hist, b, a.id, ref="os:" + a.id + ":" + norm(ref))
            p = 4
        else:
            check(False, "Operação inválida")
        s.add(x)
        s.flush()
        if p in (1, 4):
            attachments(s, x.id, f, [])
        audit(s, u, action, x.id)
        return go("/?p=" + str(p))
