import json, time, os, re
from collections import defaultdict, deque
from pathlib import Path
from decimal import Decimal
from fastapi import FastAPI, Request, Depends, Response, HTTPException, UploadFile, Form
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy import select
from sqlalchemy.orm import defer
from argon2.exceptions import VerificationError
import pyotp
from db import (
    DB,
    Record,
    Session,
    Receipt,
    Audit,
    File,
    token,
    digest,
    ph,
    key,
    base,
    demo,
    audit,
)
from schema import permissions, forms, actions, ADMIN, SUP, EXT, TECH, catalog
from domain import save, require, context, refs, visible, allowed, norm, scopefields
from documents import export, labels, qr, output, sheet

app = FastAPI(title="SIM")
limits = defaultdict(deque)


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method != "GET":
        if (
            req.headers.get("x-sim") != "1"
            or req.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "Origem inválida"}, 403)
        if (
            not req.headers.get("content-length", "").isdigit()
            or int(req.headers["content-length"]) > 45000000
        ):
            return JSONResponse({"detail": "Limite de 45 MB"}, 413)
    login = req.url.path == "/api/login"
    hits = limits[req.client.host, login]
    t = time.monotonic()
    while hits and t - hits[0] > 60:
        hits.popleft()
    if len(hits) >= (12 if login else 300):
        return JSONResponse({"detail": "Aguarde um minuto"}, 429)
    hits.append(t)
    resp = await call_next(req)
    resp.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'",
        }
    )
    return resp


@app.exception_handler(IntegrityError)
@app.exception_handler(StaleDataError)
async def conflict(req, exc):
    return JSONResponse(
        {"detail": "Duplicidade ou atualização concorrente. Confira os registros."}, 409
    )


def db():
    with DB() as s:
        yield s


def user(req: Request, s=Depends(db)):
    session = s.get(Session, digest(req.cookies.get("sim", "")))
    require(session and session.expires > time.time(), "Entre novamente", 401)
    u = s.get(Record, session.user)
    require(
        u.version == session.version and u.body["Ativo"] == "Sim",
        "Sessão encerrada",
        401,
    )
    return u


@app.get("/api/info")
def info():
    return dict(
        demo=demo,
        marca=Path("dist/marca.png").is_file(),
        mfa=bool(os.getenv("SIM_TOTP_ADMIN")),
    )


@app.post("/api/login")
def login(req: Request, p: dict, res: Response, s=Depends(db)):
    u = (
        s.query(Record)
        .filter_by(unique_key="login:" + str(p.get("login", "")).casefold())
        .first()
    )
    try:
        ok = (
            u
            and u.body["Ativo"] == "Sim"
            and ph.verify(u.password, str(p.get("password", "")))
        )
        if ok and u.body["Perfil"] == ADMIN and os.getenv("SIM_TOTP_ADMIN"):
            ok = pyotp.TOTP(os.environ["SIM_TOTP_ADMIN"]).verify(str(p.get("otp", "")))
    except VerificationError:
        ok = False
    require(ok, "Credenciais inválidas", 401)
    sid = token()
    s.add(
        Session(
            key=digest(sid),
            user=u.id,
            version=u.version,
            expires=int(time.time() + 28800),
        )
    )
    audit(s, u, u, "Entrada")
    s.commit()
    res.set_cookie(
        "sim", sid, max_age=28800, httponly=True, secure=not demo, samesite="lax"
    )
    return {"ok": True}


@app.post("/api/logout")
def logout(req: Request, res: Response, s=Depends(db)):
    s.query(Session).filter_by(key=digest(req.cookies.get("sim", ""))).delete()
    s.commit()
    res.delete_cookie("sim")


def allrows(s):
    return {r.id: r for r in s.scalars(select(Record))}


def display(s, rows, u):
    subset = visible(rows, u)
    read, write = permissions(u)
    restricted = u.body["Perfil"] in (SUP, EXT)
    result = {}
    costs = defaultdict(Decimal)
    for r in subset.values():
        b = r.body
        if (
            r.kind == "Custos"
            and b["Situação"] in ["Executado", "Faturado", "Pago"]
            and b["Categoria"] != "Insumos"
        ):
            costs[b["Equipamento"]] += Decimal(b["Valor"])
    for i, r in subset.items():
        b = context(rows, r)
        if r.kind == "Inventário":
            if "Custos" in read:
                b["Custo acumulado"] = str(costs[i])
            else:
                for k in ("Aquisição", "Substituição"):
                    b.pop(k, None)
            if restricted:
                b = {
                    k: v
                    for k, v in b.items()
                    if k
                    in [
                        "Modelo",
                        "Categoria",
                        "Fabricante",
                        "VOID",
                        "Série",
                        "Posto",
                        "Cliente",
                        "Contrato",
                        "Filial",
                        "Endereço",
                        "CEP",
                        "Acesso",
                        "Integração",
                        "Status",
                    ]
                }
        if r.kind == "Campanhas":
            b["Esperados"] = [v for v in b["Esperados"] if v in subset]
            b["Posições iniciais"] = {
                i: site
                for i, site in b.get("Posições iniciais", {}).items()
                if i in subset
            }
        if r.kind == "Etiquetas":
            b["URL"] = base + "/e/" + r.qr
        result[i] = {
            "id": i,
            "kind": r.kind,
            "version": r.version,
            "data": b,
            "names": refs(rows, b),
            "created": r.created,
            "updated": r.updated,
            "author": r.author,
            "files": [],
        }
    if not restricted:
        for f in s.scalars(select(File).options(defer(File.content))):
            if f.owner in result:
                result[f.owner]["files"].append(
                    dict(id=f.id, name=f.field, mime=f.mime)
                )
    if (
        "Auditoria" in read
        and "Custos" in read
        and not any(u.body.get(f) for f in scopefields)
    ):
        for a in s.scalars(select(Audit).order_by(Audit.at.desc()).limit(3000)):
            if a.subject in subset:
                result[a.id] = dict(
                    id=a.id,
                    kind="Auditoria",
                    data=dict(
                        Registro=a.subject,
                        Operação=a.action,
                        Justificativa=a.reason,
                        Antes=a.before,
                        Depois=a.after,
                    ),
                    author=a.who,
                    created=a.at,
                    files=[],
                    names={},
                )
    return result


@app.get("/api/state")
def state(u=Depends(user), s=Depends(db)):
    rows = allrows(s)
    read, write = permissions(u)
    return dict(
        id=u.id,
        name=u.body["Nome"],
        role=u.body["Perfil"],
        read=sorted(read),
        write=sorted(write),
        forms=forms,
        actions=actions,
        rows=list(display(s, rows, u).values()),
    )


@app.get("/api/scan/{code}")
def scan(code: str, u=Depends(user), s=Depends(db)):
    rows = allrows(s)
    r = next((r for r in rows.values() if r.qr == code), None)
    require(r and r.body["Estado"] != "Revogada", "Etiqueta inválida ou revogada", 404)
    a = rows.get(r.body.get("Equipamento"))
    require(allowed(rows, u, a or r), "Etiqueta indisponível", 403)
    if a:
        s.add(
            Record(
                id=key("Leituras"),
                kind="Leituras",
                author=u.id,
                body=dict(Equipamento=a.id, Etiqueta=r.id),
            )
        )
        s.commit()
    return {"id": (a or r).id}


@app.post("/api/save/{form}")
def submit(
    form: str,
    req: Request,
    data: str = Form(),
    uploads: list[UploadFile] = [],
    u=Depends(user),
    s=Depends(db),
):
    try:
        p = json.loads(data)
    except ValueError:
        raise HTTPException(422, "Formato inválido")
    require(isinstance(p, dict) and form in forms, "Formulário inválido")
    k = u.id + ":" + str(p.get("_key", ""))
    require(
        8 <= len(str(p.get("_key", ""))) <= 100, "Informe identificador da operação"
    )
    receipt = s.get(Receipt, k)
    if receipt:
        return receipt.result
    require(len(uploads) <= 8, "Máximo de oito anexos")
    require(
        all(
            forms[form].get(f.filename, {}).get("type") in ("photo", "pdf")
            for f in uploads
        ),
        "Campo de arquivo inválido",
    )
    files = {f.filename: f.file.read(8388609) for f in uploads}
    require(len(files) == len(uploads), "Anexo duplicado")
    if form == "Etiquetas":
        p.pop("_batch", None)
    require(
        all(
            isinstance(v, (str, int, float, type(None)))
            or field in ("Esperados", "Posições iniciais")
            for field, v in p.items()
        ),
        "Campos inválidos",
    )
    r = save(s, allrows(s), u, form, p, files)
    result = {"id": r.id}
    s.add(Receipt(key=k, result=result))
    s.commit()
    return result


@app.get("/api/file/{fid}")
def download(fid: str, u=Depends(user), s=Depends(db)):
    f = s.get(File, fid)
    rows = allrows(s)
    require(
        f and allowed(rows, u, rows[f.owner]) and u.body["Perfil"] not in (SUP, EXT),
        "Anexo restrito",
        403,
    )
    audit(s, u, rows[f.owner], "Download " + f.field)
    s.commit()
    return Response(
        f.content,
        media_type=f.mime,
        headers={
            "Content-Disposition": 'attachment; filename="SIM.'
            + ("pdf" if f.mime == "application/pdf" else "jpg")
            + '"'
        },
    )


@app.get("/api/qr/{rid}.{ext}")
def image(rid: str, ext: str, u=Depends(user), s=Depends(db)):
    rows = allrows(s)
    r = rows.get(rid)
    require(
        allowed(rows, u, r)
        and r.qr
        and r.body["Estado"] != "Revogada"
        and ext in ("svg", "png"),
        "Indisponível",
        403,
    )
    return output(qr(r, ext), ext)


@app.post("/api/labels")
def printlabels(p: dict, u=Depends(user), s=Depends(db)):
    rows = visible(allrows(s), u)
    records = [rows.get(i) for i in p["ids"]]
    require(
        records and all(r and r.qr and r.body["Estado"] != "Revogada" for r in records),
        "Seleção inválida",
        403,
    )
    result = labels(
        records,
        rows,
        p["size"],
        p["a4"],
        float(p["margin"]),
        float(p["gap"]),
        int(p["copies"]),
    )
    for r in records:
        audit(s, u, r, "PDF de etiqueta")
    s.commit()
    return result


@app.post("/api/export/{ext}")
def report(ext: str, p: dict, u=Depends(user), s=Depends(db)):
    rows = allrows(s)
    data = display(s, rows, u)
    require(
        ext in ("pdf", "xlsx")
        and 0 < len(p["ids"]) <= 3000
        and all(i in data for i in p["ids"]),
        "Seleção inválida",
        403,
    )
    items = []
    for i in p["ids"]:
        r = data[i]
        b = r["data"] | r["names"]
        b.pop("URL", None)
        if r["kind"] == "Inventário":
            b["Versão"] = r["version"]
        items.append(
            {
                ("Código SIM" if r["kind"] == "Inventário" else "Código"): i,
                "Criado": r["created"],
                "Autor": r["author"],
            }
            | b
        )
    audit(s, u, u, "Exportação " + ext, reason=str(len(items)))
    s.commit()
    return export(data[p["ids"][0]]["kind"], items, ext)


imports = catalog + ["Inventário", "Manutenções", "Custos", "Chamados"]


def columns(k):
    out = [
        f + ("*" if d["required"] else "")
        for f, d in forms[k].items()
        if d["type"] not in ("photo", "pdf")
    ]
    return out + (
        {
            "Inventário": [
                "Código SIM",
                "Versão",
                "Fabricante",
                "Categoria",
                "Cliente",
                "Contrato",
                "Filial",
                "Endereço",
                "CEP",
            ],
            "Chamados": ["Chamado oficial*", "OS"],
        }.get(k, [])
    )


@app.get("/api/model/{kind}")
def template(kind: str, u=Depends(user)):
    require(kind in imports and kind in permissions(u)[1], "Sem acesso", 403)
    return export(kind, [dict.fromkeys(columns(kind), "")], "xlsx", True)


@app.post("/api/sheet")
def preview(file: UploadFile, index: int = Form(0), u=Depends(user)):
    require(
        u.body["Perfil"] in (ADMIN, "Coordenador", "Administrativo de manutenção"),
        "Sem acesso",
        403,
    )
    try:
        return sheet(file.file.read(), file.filename.lower(), index)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Planilha inválida")


@app.post("/api/import/{kind}")
def load(kind: str, p: dict, u=Depends(user), s=Depends(db)):
    require(
        kind in imports
        and kind in permissions(u)[1]
        and u.body["Perfil"] in (ADMIN, "Coordenador", "Administrativo de manutenção"),
        "Sem acesso",
        403,
    )
    rows = allrows(s)
    errors = []
    ids = []
    changes = []
    ignored = 0
    policy = p.get("policy", "Novos")
    job = key("Planilha")
    require(0 < len(p["rows"]) <= 1000, "Quantidade inválida")
    for idx, b in enumerate(p["rows"], 2):
        try:
            with s.begin_nested():
                b = {
                    k: v
                    for k, v in b.items()
                    if k in [f.rstrip("*") for f in columns(kind)] and v != ""
                }
                for f, v in b.items():
                    if f in ("Série", "VOID", "CEP", "OS", "Chamado oficial"):
                        require(
                            isinstance(v, str)
                            and not re.fullmatch(r"[\d.]+[Ee][+-]?\d+", v),
                            f"{f} deve ser texto original",
                        )
                    t = forms[kind].get(f, {}).get("type", "")
                    if str(t).startswith("@"):
                        found = [
                            r.id
                            for r in rows.values()
                            if r.kind == t[1:]
                            and allowed(rows, u, r)
                            and v in (r.id, r.body.get("Nome"))
                        ]
                        require(len(found) == 1, f"{f} ausente ou ambíguo")
                        b[f] = found[0]
                if kind in catalog:
                    dup = any(
                        r.kind == kind
                        and norm(r.body.get("Nome")) == norm(b.get("Nome"))
                        and all(
                            r.body.get(f) == b.get(f)
                            for f in ("Contrato", "Cliente", "Fabricante", "Filial")
                        )
                        for r in rows.values()
                    )
                    if dup and policy == "Ignorar":
                        ignored += 1
                        continue
                    require(not dup, "Cadastro já existente")
                if kind == "Inventário":
                    code = b.pop("Código SIM", None)
                    version = b.pop("Versão", None)
                    dup = next(
                        (
                            r
                            for r in rows.values()
                            if r.kind == kind
                            and (
                                r.id == code
                                or b.get("VOID")
                                and r.body.get("VOID") == b["VOID"]
                            )
                        ),
                        None,
                    )
                    if dup and policy == "Ignorar":
                        ignored += 1
                        continue
                    if code:
                        require(
                            policy == "Atualizar"
                            and dup
                            and dup.id == code
                            and allowed(rows, u, dup),
                            "Confira código e modalidade",
                        )
                        require(
                            str(dup.version) == str(version),
                            "Versão incorreta ou desatualizada",
                        )
                        require(code not in ids, "Máquina repetida na planilha")
                        fields = (
                            "Observações",
                            "Condição",
                            "Horímetro",
                            "Descrição",
                            "Status",
                            "Localização interna",
                        )
                        for field in b:
                            if field in forms[kind] and field not in fields:
                                require(
                                    b[field] == dup.body.get(field),
                                    f"{field} requer edição individual",
                                )
                        require(
                            b.get("Status") != "Baixado",
                            "Baixa exige revisão individual",
                        )
                        diff = {
                            f: [dup.body.get(f), b[f]]
                            for f in fields
                            if f in b and dup.body.get(f) != b[f]
                        }
                        require(diff, "Nenhuma alteração aplicável")
                        changes.append([code, diff])
                        b = (
                            dup.body
                            | b
                            | dict(
                                _id=code, _version=version, _reason="Planilha " + job
                            )
                        )
                if kind == "Chamados":
                    require(b.get("Chamado oficial"), "Informe chamado oficial")
                    from domain import snapshot

                    a = rows.get(b.get("Equipamento"))
                    require(a, "Selecione a máquina")
                    require(
                        b.get("Tipo") in ("Manutenção", "Insumos")
                        and b.get("Descrição"),
                        "Informe tipo e descrição",
                    )
                    r = Record(
                        id=key(kind),
                        author=u.id,
                        kind=kind,
                        unique_key="oficial:" + b["Chamado oficial"].casefold(),
                        body=snapshot(rows, a)
                        | b
                        | dict(
                            Origem="Importação histórica",
                            Fila="Vinculado manualmente",
                            Situação="Histórico",
                        ),
                    )
                    from db import links

                    s.add(r)
                    links(s, r)
                    audit(s, u, r, "Importação histórica", {})
                else:
                    r = save(s, rows, u, kind, b, source="Planilha " + job)
                    if kind == "Inventário":
                        ctx = context(rows, r)
                        names = refs(rows, ctx)
                        for f in [
                            "Fabricante",
                            "Categoria",
                            "Cliente",
                            "Contrato",
                            "Filial",
                            "Endereço",
                            "CEP",
                        ]:
                            require(
                                not b.get(f) or b[f] in (names.get(f), ctx.get(f)),
                                f"{f} diverge do cadastro",
                            )
                s.flush()
                ids.append(r.id)
        except (HTTPException, IntegrityError) as e:
            errors.append(
                f"Linha {idx} · " + getattr(e, "detail", "Registro duplicado")
            )
            rows = allrows(s)
    if p.get("confirm") is True and not errors:
        s.commit()
    else:
        s.rollback()
    return dict(errors=errors, ids=ids, changes=changes, ignored=ignored)


app.mount("/assets", StaticFiles(directory="dist/assets", check_dir=False))


@app.get("/")
@app.get("/e/{code}")
def home(code: str = ""):
    return FileResponse("dist/index.html")


@app.get("/{filename}")
def public(filename: str):
    require(
        filename in ("sw.js", "manifest.webmanifest", "icon.png", "marca.png")
        and Path("dist", filename).is_file(),
        "Indisponível",
        404,
    )
    return FileResponse("dist/" + filename)


@app.get("/api/finance/{rid}")
def metrics(rid: str, begin: str = "", end: str = "", s=Depends(db), u=Depends(user)):
    from finance import analysis

    rows = visible(allrows(s), u)
    require(
        "Custos" in permissions(u)[0]
        and rid in rows
        and rows[rid].kind == "Inventário",
        "Sem acesso",
        403,
    )
    return analysis(rows, rows[rid], begin, end or "9999-12-31")


from pydantic import BaseModel, Field


class BatchStatus(BaseModel):
    versions: dict[str, int] = Field(min_length=1, max_length=200)
    status: str
    reason: str = Field(min_length=1, max_length=500)


@app.post("/api/status")
def batch(payload: BatchStatus, u=Depends(user), s=Depends(db)):
    require(payload.status != "Baixado", "Baixa exige análise individual")
    rows = allrows(s)
    for i, version in payload.versions.items():
        r = rows.get(i)
        require(
            r and r.kind == "Inventário" and allowed(rows, u, r), "Acesso restrito", 403
        )
        save(
            s,
            rows,
            u,
            "Inventário",
            r.body
            | dict(
                Status=payload.status, _id=i, _version=version, _reason=payload.reason
            ),
        )
    s.commit()
    return {"count": len(payload.versions)}


@app.post("/api/manual/{rid}")
def manual(rid: str, u=Depends(user), s=Depends(db)):
    from integration import adapters

    rows = allrows(s)
    r = rows.get(rid)
    require(
        r
        and r.kind == "Chamados"
        and allowed(rows, u, r)
        and "Chamados" in permissions(u)[1]
        and u.body["Perfil"] not in (SUP, EXT, TECH),
        "Sem permissão",
        403,
    )
    result = adapters["Manual"].prepare(display(s, rows, u)[rid])
    audit(s, u, r, "Preparar encaminhamento manual")
    s.commit()
    return {"text": result}
