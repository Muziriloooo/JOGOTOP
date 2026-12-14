import os, tempfile, io, json, uuid
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    SIM_MODE="demo", SIM_DEMO_DB="sqlite:///" + tmp.name + "/test.db", SIM_TOTP_ADMIN=""
)
from app import app
from db import seed, engine, base
from maintenance import backup, restore
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
import zxingcpp, openpyxl, pytest


@pytest.fixture(scope="module", autouse=True)
def init():
    command.upgrade(Config("alembic.ini"), "head")
    seed()


def login(user="admin", pwd="Demo-SIM-2026"):
    c = TestClient(app, headers={"x-sim": "1"})
    assert c.post("/api/login", json=dict(login=user, password=pwd)).status_code == 200
    return c


def state(c):
    return {x["id"]: x for x in c.get("/api/state").json()["rows"]}


def save(c, k, p, files=None, status=200):
    res = c.post(
        "/api/save/" + k,
        data=dict(data=json.dumps({"_key": uuid.uuid4().hex} | p)),
        files=[("uploads", (f, v)) for f, v in (files or {}).items()],
    )
    assert res.status_code == status, res.text
    return res.json().get("id")


def action(c, k, i, p, status=200):
    r = state(c)[i]
    return save(
        c, k, dict(_kind=r["kind"], _id=i, _version=r["version"]) | p, status=status
    )


def photos():
    result = {}
    for i, k in enumerate(
        ["Equipamento completo", "Etiqueta do fabricante", "Item com problema"]
    ):
        b = io.BytesIO()
        Image.new("RGB", (80, 80), ["blue", "red", "green"][i]).save(b, "PNG")
        result[k] = b.getvalue()
    return result


def test_flow():
    c = login()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Modelo", "Posto", "VOID", "Série", "Status"])
    ws.append(["GTW 20", "Terminal 3", "0000101", "0000987", "Operacional"])
    buf = io.BytesIO()
    wb.save(buf)
    data = c.post("/api/sheet", files={"file": ("teste.xlsx", buf.getvalue())}).json()[
        "rows"
    ]
    rows = [dict(zip(*data))]
    assert not c.post("/api/import/Inventário", json=dict(rows=rows)).json()["errors"]
    a = c.post("/api/import/Inventário", json=dict(rows=rows, confirm=True)).json()[
        "ids"
    ][0]
    assert c.post("/api/import/Inventário", json=dict(rows=rows, confirm=True)).json()[
        "errors"
    ]
    r = state(c)[a]
    assert r["data"]["VOID"] == "0000101" and r["data"]["Série"] == "0000987"
    tag = save(c, "Etiquetas", dict(Equipamento=a, Quantidade=1, Responsável="Ana"))
    img = c.get("/api/qr/" + tag + ".png")
    url = zxingcpp.read_barcode(Image.open(io.BytesIO(img.content))).text
    assert url.startswith(base + "/e/")
    scan = "/api/scan/" + url.split("/")[-1]
    assert c.get(scan).json()["id"] == a
    assert c.get("/api/qr/" + tag + ".svg").status_code == 200
    for count in [1, 4]:
        assert c.post(
            "/api/labels",
            json=dict(
                ids=[tag] * count,
                size="50x30",
                a4=count > 1,
                margin=10,
                gap=2,
                copies=1,
            ),
        ).content.startswith(b"%PDF")
    p = dict(
        Equipamento=a,
        Tipo="Manutenção",
        Nome="Ana",
        Telefone="11999999999",
        Descrição="Teste",
        Acesso="Portaria",
        Integração="Não",
        _key=uuid.uuid4().hex,
        _qr=url.split("/")[-1],
    )
    pics = photos()
    save(c, "Chamados", p, status=422)
    save(c, "Chamados", p, pics | {"Arquivo": b"fake"}, 422)
    save(
        c,
        "Chamados",
        p,
        pics | {"Item com problema": pics["Equipamento completo"]},
        422,
    )
    t = save(c, "Chamados", p, pics)
    assert save(c, "Chamados", p, pics) == t
    assert state(c)[t]["data"]["Fila"] == "Aguardando encaminhamento"
    action(
        c, "Encaminhamento", t, dict(Fila="Resultado incerto", Motivo="Timeout manual")
    )
    action(
        c,
        "Encaminhamento",
        t,
        dict(Fila="Aguardando encaminhamento", Motivo="Reenvio"),
        422,
    )
    action(
        c,
        "Vincular",
        t,
        {"Chamado oficial": "DEMO-888", "OS": "01", "Situação": "Aberto"},
    )
    m = save(
        c,
        "Manutenções",
        dict(
            Equipamento=a,
            Chamado=t,
            Técnico="João",
            Data="2026-01-01",
            Diagnóstico="Teste",
            Serviço="Revisão",
            Resultado="Liberado",
            OS="01",
        ),
    )
    for i, cat in enumerate(["Peças", "Mão de obra"]):
        b = {
            "Item único": str(i),
            "Equipamento": a,
            "Manutenção": m,
            "Categoria": cat,
            "Descrição": "Reparo",
            "Valor": "1450,00",
            "Situação": "Executado",
            "Competência": "2026-01-01",
            "OS": "01",
        }
        item = save(c, "Custos", b)
        save(c, "Custos", b, status=409)
        for status in ["Faturado", "Pago"]:
            action(c, "Custos", item, b | dict(Situação=status, _reason="Avanço"))
    assert state(c)[a]["data"]["Custo acumulado"] == "2900.00"
    assert c.post("/api/export/pdf", json={"ids": [m]}).content.startswith(b"%PDF")
    site = next(
        x["id"]
        for x in state(c).values()
        if x["kind"] == "Postos" and x["id"] != r["data"]["Posto"]
    )
    tr = save(c, "Transferências", dict(Equipamento=a, Destino=site, Motivo="Mudança"))
    for status in ["Autorizada", "Em transporte", "Recebida"]:
        assert state(c)[a]["data"]["Posto"] != site
        action(c, "Movimentar", tr, dict(Situação=status, Responsável="Ana"))
    assert c.get(scan).json()["id"] == a
    final = state(c)
    assert (
        final[a]["data"]["Posto"] == site
        and final[m]["data"]["Posto"] == r["data"]["Posto"] == final[t]["data"]["Posto"]
    )
    camp = save(c, "Campanhas", dict(Nome="Teste", Posto=site))
    assert a in state(c)[camp]["data"]["Esperados"]
    check = dict(Campanha=camp, Equipamento=a, Posto=site, Resultado="VOID ausente")
    save(c, "Conferências", check)
    save(c, "Conferências", check, status=409)
    d = next(
        x
        for x in state(c).values()
        if x["kind"] == "Divergências" and x["data"].get("Campanha") == camp
    )
    action(c, "Conciliar", d["id"], dict(Parecer="Revisado"))
    assert any(
        x["kind"] == "Auditoria" and x["data"]["Registro"] == a
        for x in state(c).values()
    )


def test_labels():
    c = login()
    tag = save(c, "Etiquetas", dict(Quantidade=3, Responsável="Ana"))
    scan = "/api/scan/" + state(c)[tag]["data"]["URL"].split("/")[-1]
    assert c.get(scan).json()["id"] == tag
    action(
        c,
        "Etiqueta",
        tag,
        dict(Estado="Associada", Equipamento="SIM-000001", Motivo="Lote"),
    )
    action(
        c,
        "Etiqueta",
        tag,
        dict(Estado="Associada", Equipamento="SIM-000002", Motivo="Lote"),
        409,
    )
    action(c, "Etiqueta", tag, dict(Estado="Revogada", Motivo="Dano"))
    assert c.get(scan).status_code == 404


def test_access():
    assert TestClient(app).get("/api/state").status_code == 401
    assert TestClient(app).post("/api/login", json={}).status_code == 403
    c = login()
    a = state(c)["SIM-000001"]
    save(
        c,
        "Usuários",
        dict(
            Nome="Teste",
            Login="super",
            Senha="123456789012",
            Ativo="Sim",
            Perfil="Supervisor",
            Posto=a["data"]["Posto"],
        ),
    )
    user = login("super", "123456789012")
    data = state(user)
    assert "SIM-000002" not in data and "Aquisição" not in data[a["id"]]["data"]
    save(user, "Custos", {}, status=403)
    assert user.get("/api/file/qualquer").status_code == 403
    assert (
        user.post("/api/export/pdf", json=dict(ids=["SIM-000002"])).status_code == 403
    )


def test_backup(tmp_path):
    file = backup(Path(engine.url.database), tmp_path)
    assert restore(file, tmp_path / "restore.db") > 120


def test_inventory():
    c = login()
    a = state(c)["SIM-000001"]["data"]
    b = dict(Modelo=a["Modelo"], Posto=a["Posto"], Status="Operacional", VOID="001111")
    i = save(c, "Inventário", b)
    save(c, "Inventário", b, status=409)
    action(c, "Inventário", i, b | dict(VOID="001112"), 422)
    action(c, "Inventário", i, b | dict(VOID="001112", _reason="Correção"))


def test_finance():
    c = login()
    a = save(
        c,
        "Inventário",
        dict(
            Modelo=state(c)["SIM-000001"]["data"]["Modelo"],
            Posto=state(c)["SIM-000001"]["data"]["Posto"],
            Status="Operacional",
            Aquisição="10000",
        ),
    )
    for i, st in enumerate(
        ["Orçado", "Executado", "Pago", "Cancelado", "Estornado", "Aprovado"]
    ):
        save(
            c,
            "Custos",
            {
                "Item único": "finance-" + str(i),
                "Equipamento": a,
                "Categoria": "Peças",
                "Descrição": "Reparo",
                "Valor": "1450,01",
                "Situação": st,
                "Competência": "2026-01-01",
            },
        )
    for day in ["01", "09"]:
        save(
            c,
            "Manutenções",
            dict(
                Equipamento=a,
                Técnico="João",
                Data="2026-01-" + day,
                Diagnóstico="Teste",
                Serviço="Revisão",
                Resultado="Liberado",
                Componente="Motor",
            ),
        )
    data = c.get("/api/finance/" + a).json()
    assert data["metrics"]["Custo efetivo"] == "R$ 2.900,02"
    assert data["metrics"]["Aprovado"] == "R$ 1.450,01"
    assert data["repeats"][0]["days"] == [8]
    assert (
        c.get("/api/finance/" + a + "?begin=2026-02-01").json()["metrics"][
            "Custo efetivo"
        ]
        == "R$ 0,00"
    )


def test_upload_and_scope():
    c = login()
    p = dict(
        Equipamento=next(
            r["id"]
            for r in state(c).values()
            if r["kind"] == "Inventário" and r["names"]["Fabricante"] == "Kärcher"
        ),
        Tipo="Insumos",
        Nome="Ana",
        Telefone="11999999999",
        Descrição="Teste",
        Acesso="Portaria",
        Integração="Não",
    )
    save(c, "Chamados", p, photos(), 422)
    i = save(c, "Chamados", p | {"Exceção de etiqueta": "Ilegível"}, photos())
    r = state(c)[i]
    assert r["data"]["Fila"] == "Aguardando conferência"
    path = "/api/file/" + r["files"][0]["id"]
    assert c.get(path).headers["content-type"] == "image/jpeg"
    save(
        c,
        "Usuários",
        dict(
            Nome="Teste",
            Login="sup2",
            Senha="123456789012",
            Ativo="Sim",
            Perfil="Supervisor",
            Posto=r["data"]["Posto"],
        ),
    )
    other = login("sup2", "123456789012")
    assert other.get(path).status_code == 403
    assert other.get("/api/finance/" + p["Equipamento"]).status_code == 403
    assert other.get("/api/state").json()["rows"][0]["kind"] == "Inventário"


def test_formula():
    c = login()
    v = save(c, "Clientes", dict(Nome="=1+1"))
    out = c.post("/api/export/xlsx", json={"ids": [v]})
    sheet = openpyxl.load_workbook(io.BytesIO(out.content)).active
    assert sheet["D2"].data_type == "s"
    sheet["A2"] = "=1+2"
    blob = io.BytesIO()
    sheet.parent.save(blob)
    assert (
        c.post("/api/sheet", files={"file": ("doc.xlsx", blob.getvalue())}).status_code
        == 422
    )


def test_conflict():
    c = login()
    id = save(c, "Clientes", dict(Nome="Origem"))
    action(c, "Clientes", id, dict(Nome="Mudança"))
    save(c, "Clientes", dict(_id=id, _version=1, Nome="Versão antiga"), status=409)


def test_update_import():
    c = login()
    id = "SIM-000090"
    r = state(c)[id]
    p = dict(
        policy="Atualizar",
        rows=[
            {
                "Código SIM": id,
                "Versão": r["version"],
                "Observações": "Atualização de teste",
            }
        ],
    )
    assert c.post("/api/import/Inventário", json=p).json()["changes"]
    assert state(c)[id]["version"] == r["version"]
    p["confirm"] = True
    assert not c.post("/api/import/Inventário", json=p).json()["errors"]
    assert c.post("/api/import/Inventário", json=p).json()["errors"]
    assert state(c)[id]["data"]["Observações"] == "Atualização de teste"


def test_batch_and_manual():
    c = login()
    items = state(c)
    ids = ["SIM-000020", "SIM-000021"]
    p = dict(
        versions={i: items[i]["version"] for i in ids},
        status="Indisponível",
        reason="Verificação",
    )
    assert c.post("/api/status", json=p).status_code == 200
    assert c.post("/api/status", json=p).status_code == 409
    t = next(i for i, r in items.items() if r["kind"] == "Chamados")
    assert t in c.post("/api/manual/" + t, json={}).json()["text"]
    from integration import adapters

    with pytest.raises(PermissionError):
        adapters["API"].prepare(items[t])
