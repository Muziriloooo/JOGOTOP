import re, unicodedata, io, hashlib
from datetime import date, time
from fastapi import HTTPException
from PIL import Image, ImageOps
from pypdf import PdfReader
from db import Record, File, Link, audit, links, key, now, ph, token
from schema import forms, permissions, actions, ADMIN, COORD, TECH, SUP, EXT, catalog


def require(ok, msg="Acesso negado", code=422):
    if not ok:
        raise HTTPException(code, msg)


def norm(v):
    return (
        unicodedata.normalize("NFKD", str(v).lower()).encode("ascii", "ignore").decode()
    )


def refs(rows, b):
    return {
        k: rows[v].body["Nome"]
        for k, v in b.items()
        if isinstance(v, str)
        and v in rows
        and "Nome" in rows[v].body
        and k
        in [
            "Modelo",
            "Categoria",
            "Fabricante",
            "Cliente",
            "Filial",
            "Contrato",
            "Posto",
            "Fornecedor",
            "Destino",
        ]
    }


def context(rows, r):
    b = r.body.copy()
    if r.kind == "Inventário":
        m = rows[b["Modelo"]].body
        b.update(Fabricante=m["Fabricante"], Categoria=m["Categoria"])
    if r.kind in (
        "Inventário",
        "Postos",
        "Contratos",
        "Campanhas",
        "Usuários",
        "Conferências",
        "Divergências",
    ):
        if r.kind in (
            "Inventário",
            "Conferências",
            "Divergências",
            "Campanhas",
        ) and b.get("Posto"):
            site = rows[b["Posto"]].body
            b.update(
                {
                    f: site.get(f, "")
                    for f in ("Contrato", "Endereço", "CEP", "Acesso", "Integração")
                }
            )
        if b.get("Contrato"):
            c = rows[b["Contrato"]].body
            b.update(Cliente=c["Cliente"], Filial=c["Filial"])
    return b


def snapshot(rows, a):
    b = context(rows, a)
    return {
        k: b.get(k, "")
        for k in (
            "Cliente",
            "Filial",
            "Contrato",
            "Posto",
            "Endereço",
            "CEP",
            "VOID",
            "Série",
            "Modelo",
            "Fabricante",
            "Categoria",
        )
    } | {"Local original": " · ".join(refs(rows, b).values())}


scopefields = ["Cliente", "Filial", "Contrato", "Posto"]


def allowed(rows, u, r):
    if not r:
        return False
    read, _ = permissions(u)
    if r.kind not in read:
        return False
    if r.kind == "Chamados" and u.body["Perfil"] in (SUP, EXT) and r.author != u.id:
        return False
    scope = {k: v for k, v in u.body.items() if k in scopefields and v}
    if u.body.get("Perfil") == EXT and not scope:
        return False
    if not scope:
        return True
    if r.kind in ("Modelos", "Fabricantes", "Categorias"):
        return True
    if r.kind in ("Clientes", "Contratos", "Filiais", "Postos"):
        field = {
            "Clientes": "Cliente",
            "Contratos": "Contrato",
            "Filiais": "Filial",
            "Postos": "Posto",
        }[r.kind]
        return any(
            x.kind == "Postos"
            and (p := context(rows, x) | {"Posto": x.id}).get(field) == r.id
            and all(p.get(k) == v for k, v in scope.items())
            for x in rows.values()
        )
    if r.kind in ("Etiquetas", "Leituras"):
        return allowed(rows, u, rows.get(r.body.get("Equipamento")))
    b = context(rows, r)
    return all(b.get(k) == v for k, v in scope.items())


def visible(rows, u):
    return {i: r for i, r in rows.items() if allowed(rows, u, r)}


def checkfile(data, kind):
    require(0 < len(data) <= 8 * 1024**2, "Anexo vazio ou acima de 8 MB")
    out = io.BytesIO()
    try:
        if kind == "pdf":
            if not data.startswith(b"%PDF-"):
                raise ValueError
            pdf = PdfReader(io.BytesIO(data), strict=True)
            if (
                pdf.is_encrypted
                or not len(pdf.pages)
                or any(
                    x in data
                    for x in [
                        b"/JS",
                        b"/JavaScript",
                        b"/Launch",
                        b"/EmbeddedFile",
                        b"/OpenAction",
                    ]
                )
            ):
                raise ValueError
            return "application/pdf", data
        im = Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"])
        if im.width * im.height > 24000000:
            raise ValueError
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1920, 1920))
        im.save(out, "JPEG", quality=86)
        return "image/jpeg", out.getvalue()
    except Exception:
        raise HTTPException(
            422, "Anexo inválido. Use JPEG, PNG, WebP ou PDF conforme o campo."
        )


def validate(rows, u, form, data, files, old):
    out = {}
    blobs = []
    hashes = set()
    for f, d in forms[form].items():
        t = d["type"]
        v = str(data.get(f, "")).strip()
        if t in ("photo", "pdf"):
            if f in files:
                mime, blob = checkfile(files[f], t)
                fingerprint = hashlib.sha256(blob).digest()
                require(
                    fingerprint not in hashes,
                    "Envie fotos diferentes para cada evidência",
                )
                hashes.add(fingerprint)
                blobs.append(File(field=f, mime=mime, content=blob))
                v = "Anexado"
            else:
                v = old.get(f, "")
        require(v or not d["required"], f"Informe {f}")
        if not v:
            continue
        require(len(v) <= (4000 if t == "area" else 220), f"{f} excede o limite")
        if isinstance(t, list):
            require(v in t, f"{f} inválido")
        elif t.startswith("@"):
            r = rows.get(v)
            require(
                r and r.kind == t[1:] and allowed(rows, u, r),
                f"{f} inválido ou sem acesso",
            )
        elif t in ("money", "number"):
            require(re.fullmatch(r"[0-9]{1,12}([.,][0-9]{1,2})?", v), f"{f} inválido")
            v = v.replace(",", ".")
        elif t in ("date", "time"):
            try:
                (date if t == "date" else time).fromisoformat(v)
            except ValueError:
                raise HTTPException(422, f"{f} inválido")
        elif t == "tel":
            require(
                re.fullmatch(r"\d{10,13}", re.sub(r"[ +()-]", "", v)),
                "Verifique o telefone com DDD",
            )
        out[f] = v
    return out, blobs


def save(s, rows, u, form, data, files=None, source="SIM"):
    cmd = form in actions.get(data.get("_kind"), [])
    k = data["_kind"] if cmd else form
    require(k in permissions(u)[1], "Sem permissão", 403)
    r = rows.get(data.get("_id"))
    old = {}
    if data.get("_id") or cmd:
        require(r and r.kind == k and allowed(rows, u, r), "Registro indisponível", 403)
        require(
            str(r.version) == str(data.get("_version")),
            "Registro alterado. Atualize e confira novamente.",
            409,
        )
        old = r.body.copy()
        require(
            cmd
            or k
            in catalog
            + ["Inventário", "Custos", "Usuários", "Integrações", "Substituições"],
            "Operação indisponível",
        )
    else:
        r = Record(id=key(k), kind=k, author=u.id)
    if k == "Usuários":
        require(
            not any(u.body.get(f) for f in scopefields)
            and not u.body.get("Bloquear módulos"),
            "Administração de contas exige acesso global",
            403,
        )
    b, blobs = validate(rows, u, form, data, files or {}, old)
    role = u.body["Perfil"]
    reason = str(data.get("_reason", "")).strip()[:500] or b.get("Motivo", "")
    a = rows.get(b.get("Equipamento") or old.get("Equipamento"))
    if a:
        require(allowed(rows, u, a), "Equipamento fora de escopo", 403)
        if data.get("_assetVersion"):
            require(
                str(a.version) == str(data["_assetVersion"]),
                "Equipamento atualizado. Revise os dados.",
                409,
            )
        if not old and k not in ("Etiquetas", "Conferências", "Divergências"):
            require(a.body["Status"] != "Baixado", "Equipamento baixado")
            b = snapshot(rows, a) | b
    if k == "Chamados" and not cmd:
        require(
            all(b.get(f) for f in ("CEP", "Endereço", "Cliente", "Filial")),
            "Posto incompleto. Solicite atualização do endereço e CEP.",
        )
    if cmd:
        if form == "Movimentar":
            nxt = b["Situação"]
            transitions = {
                "Solicitada": ["Autorizada", "Cancelada"],
                "Autorizada": ["Em transporte", "Cancelada"],
                "Em transporte": ["Recebida", "Com divergência"],
                "Com divergência": ["Recebida", "Cancelada"],
            }
            require(
                nxt in transitions.get(old["Situação"], []), "Transição não permitida"
            )
            if nxt in ("Autorizada", "Cancelada"):
                require(role in (ADMIN, COORD), "Exige coordenação", 403)
            if nxt in ("Recebida", "Cancelada"):
                r.unique_key = None
            if nxt == "Recebida":
                require(a.body["Posto"] == old["Posto"], "Origem desatualizada", 409)
                prior = a.body
                a.body = prior | {"Posto": old["Destino"]}
                links(s, a)
                audit(s, u, a, "Recebimento", prior, r.id)
            b[nxt] = now() + " · " + b["Responsável"]
        elif form == "Etiqueta":
            require(old["Estado"] != "Revogada", "Etiqueta revogada")
            require(
                not old.get("Equipamento")
                or b.get("Equipamento", old["Equipamento"]) == old["Equipamento"],
                "Etiqueta já associada",
                409,
            )
            if b["Estado"] in ("Associada", "Instalada", "Conferida"):
                require(a, "Selecione a máquina")
            if b["Estado"] in ("Disponível", "Distribuída"):
                require(not a, "Etiqueta já vinculada")
            if b["Estado"] == "Associada":
                require(not old.get("Equipamento"), "Etiqueta já vinculada", 409)
            if b["Estado"] == "Instalada":
                b["Instalação"] = now()
            if b["Estado"] == "Revogada":
                require(role != TECH, "Sem permissão", 403)
        elif form == "Conciliar":
            require(role in (ADMIN, COORD), "Exige coordenação", 403)
            b.update(Situação="Resolvida", Aprovador=u.id)
        elif form == "Encerrar":
            b.update(Situação="Encerrada")
        elif form == "Vincular":
            require(role not in (SUP, EXT, TECH), "Sem permissão", 403)
            b["Fila"] = "Vinculado manualmente"
            r.unique_key = "oficial:" + b["Chamado oficial"].casefold()
        elif form == "Encaminhamento":
            require(role not in (SUP, EXT, TECH), "Sem permissão", 403)
            require(
                not old.get("Chamado oficial")
                and old.get("Fila") != "Resultado incerto"
                or b["Fila"] == "Aguardando conferência"
                and not old.get("Chamado oficial"),
                "Confira o resultado antes de reenviar",
            )
        b = old | b
    elif k == "Usuários":
        require(
            not old or r.id != u.id, "Use outro administrador para alterar sua conta"
        )
        if b["Perfil"] in (SUP, EXT):
            require(any(b.get(f) for f in scopefields), "Selecione o escopo autorizado")
        r.unique_key = "login:" + b["Login"].casefold()
        pwd = b.pop("Senha", "")
        require((old and not pwd) or len(pwd) >= 12, "Senha mínima de 12 caracteres")
        if pwd:
            r.password = ph.hash(pwd)
    elif k == "Inventário":
        cat = rows[rows[b["Modelo"]].body["Categoria"]]
        for name in cat.body.get("Campos personalizados", "").split(","):
            f = "Extra · " + name.strip()
            if name.strip() and data.get(f):
                b[f] = str(data[f])[:220]
        if old:
            require(reason, "Justifique a alteração")
            require(old["Posto"] == b["Posto"], "Use uma transferência")
            require(old["Status"] != "Baixado", "Baixa definitiva")
        if b["Status"] == "Baixado":
            require(
                role in (ADMIN, COORD) and reason,
                "Baixa exige coordenação e justificativa",
            )
        if b.get("Patrimônio") == "Confirmado":
            require(b.get("VOID"), "Informe VOID")
        if b.get("Validação da série") == "Confirmada":
            require(b.get("Série"), "Informe série")
        r.unique_key = "void:" + b["VOID"].casefold() if b.get("VOID") else None
        r.serial = b["Modelo"] + ":" + b["Série"].casefold() if b.get("Série") else None
        if r.serial:
            require(
                not any(
                    x.kind == k
                    and x.id != r.id
                    and x.body["Modelo"] == b["Modelo"]
                    and x.body.get("Série", "").casefold() == b["Série"].casefold()
                    for x in rows.values()
                ),
                "Possível série duplicada. Confira o cadastro.",
            )
        if "Custos" not in permissions(u)[0]:
            for f in ("Aquisição", "Substituição"):
                b.pop(f, None)
                if f in old:
                    b[f] = old[f]
    elif k == "Chamados":
        if not b.get("Exceção de etiqueta"):
            require(b.get("Etiqueta do fabricante"), "Envie a etiqueta")
            if "karcher" in norm(rows[b["Fabricante"]].body["Nome"]):
                require(b.get("Etiqueta Kärcher"), "Envie a foto específica Kärcher")
        if data.get("_qr"):
            require(
                any(
                    x.qr == data["_qr"]
                    and x.body.get("Equipamento") == a.id
                    and x.body["Estado"] != "Revogada"
                    for x in rows.values()
                ),
                "QR inválido",
            )
            source = "QR Code"
        b.update(
            Origem=source,
            Situação="Aberto",
            Fila="Aguardando conferência"
            if b.get("Exceção de etiqueta")
            else "Aguardando encaminhamento",
        )
    elif k in ("Custos", "Manutenções"):
        for f in ("Chamado", "Manutenção"):
            if b.get(f):
                require(
                    rows[b[f]].body["Equipamento"] == a.id, "Vínculo de outra máquina"
                )
        if k == "Custos":
            if old:
                require(
                    reason
                    and old["Equipamento"] == a.id
                    and old["Item único"] == b["Item único"],
                    "Preserve máquina e item e justifique a alteração",
                )
                b = old | b
            r.unique_key = "item:" + b["Item único"].casefold()
        else:
            r.unique_key = "man:" + str(
                [a.id, b.get("OS"), b["Data"], b["Serviço"].casefold(), b.get("Início")]
            )
    elif k == "Transferências":
        require(
            not any(
                x.kind == k
                and x.body["Equipamento"] == a.id
                and x.body["Situação"] not in ("Recebida", "Cancelada")
                for x in rows.values()
            ),
            "Já existe transferência pendente",
        )
        r.unique_key = "mov:" + a.id
        require(b["Destino"] != b["Posto"], "Selecione outro destino")
        b.update(Situação="Solicitada")
    elif k == "Substituições":
        require(b["Reserva"] != a.id, "Escolha outra máquina")
    elif k == "Campanhas":
        b.update(
            Esperados=[
                x.id
                for x in rows.values()
                if x.kind == "Inventário"
                and allowed(rows, u, x)
                and all(
                    context(rows, x).get(f) == b[f]
                    for f in scopefields + ["Categoria", "Galpão"]
                    if b.get(f)
                )
            ],
            Situação="Aberta",
        )
        b["Posições iniciais"] = {i: rows[i].body["Posto"] for i in b["Esperados"]}
    elif k == "Conferências":
        c = rows[b["Campanha"]]
        require(c.body["Situação"] == "Aberta", "Campanha encerrada")
        r.unique_key = "check:" + c.id + a.id
        if (
            b["Posto"] != c.body.get("Posições iniciais", {}).get(a.id, a.body["Posto"])
            and b["Resultado"] == "Encontrado"
        ):
            b["Resultado"] = "Encontrado em outro local"
        if a.id not in c.body["Esperados"]:
            b["Excedente"] = "Sim"
    elif k == "Divergências":
        b.update(Situação="Pendente")
    elif k == "Etiquetas":
        require(
            b["Quantidade"].isdigit() and 1 <= int(b["Quantidade"]) <= 200,
            "Quantidade de 1 a 200",
        )
        b.update(
            Estado="Associada" if a else "Disponível", Lote=data.get("_batch") or r.id
        )
        r.qr = token()
    r.body = b
    require(allowed(rows, u, r), "Fora de escopo", 403)
    s.add(r)
    rows[r.id] = r
    links(s, r)
    for f in blobs:
        f.owner = r.id
        s.add(f)
    audit(
        s,
        u,
        r,
        form if cmd else ("Editar " if old else "Criar ") + k,
        old,
        reason or source,
    )
    if k == "Campanhas" and not cmd:
        for i in b["Esperados"]:
            s.add(Link(source=r.id, field="previsto:" + i, target=i))
    if k == "Etiquetas" and not cmd:
        for _ in range(int(b["Quantidade"]) - 1):
            save(s, rows, u, k, data | {"Quantidade": "1", "_batch": r.id})
    if (
        k == "Conferências" and (b["Resultado"] != "Encontrado" or b.get("Excedente"))
    ) or (k == "Chamados" and not cmd and b.get("Divergência de localização")):
        d = Record(
            kind="Divergências",
            id=key("Divergências"),
            author=u.id,
            body={f: b[f] for f in ("Campanha", "Equipamento", "Posto") if f in b}
            | dict(
                Situação="Pendente",
                Descrição=b.get("Divergência de localização") or b.get("Resultado"),
                Origem=r.id,
            ),
        )
        s.add(d)
        rows[d.id] = d
        links(s, d)
        audit(s, u, d, "Divergência", {})
    return r
