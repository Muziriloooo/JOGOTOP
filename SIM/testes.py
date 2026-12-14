import os, tempfile, io
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    SIM_DATABASE="sqlite:///" + Path(tmp.name, "test.db").as_posix(),
    SIM_URL="http://testserver",
)
from app import app, fields, inv, Item, DB, hist, costs, photos
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
import zxingcpp
from openpyxl import Workbook


def test_fluxo():
    c = TestClient(app, headers={"x-sim": "1"})
    pub = TestClient(app, headers={"x-sim": "1"})
    assert "Criar administrador" in c.get("/").text
    assert (
        c.post("/login", data=dict(login="teste", senha="teste12345678")).status_code
        == 200
    )
    b = dict.fromkeys(fields[inv], "Exemplo") | {
        "VOID": "00012",
        "Número de série": "00034",
        "Status": "Operacional",
        "Fabricante": "WAP",
    }
    assert c.post("/equipamento", data=b).status_code == 200
    assert c.post("/equipamento", data=b).status_code == 409
    with DB() as s:
        a = s.query(Item).filter_by(kind=inv).one()
    for p in range(6):
        assert c.get("/?p=" + str(p)).status_code == 200
    pdf = c.get("/?doc=pdf&ids=" + a.id).content
    img = PdfReader(io.BytesIO(pdf)).pages[0].images[0].image
    url = zxingcpp.read_barcode(img).text
    assert (
        url
        == zxingcpp.read_barcode(
            Image.open(io.BytesIO(c.get("/?doc=png&id=" + a.id).content))
        ).text
    )
    page = pub.get(url).text
    assert (
        "00012" in page and "00034" in page and "Observações</small>Exemplo" not in page
    )
    f = {
        "qr": a.qr,
        "versao": a.created,
        "nonce": "teste",
        "Nome": "Ana",
        "Telefone": "11999999999",
        "Descrição do problema": "Ruído",
        "Tipo": "Manutenção",
        "Necessita integração": "Não",
        "Responsável pela liberação de acesso": "Ana",
    }
    assert pub.post("/solicitar", data=f).status_code == 422
    files = {}
    for k, color in zip(photos(a), ["red", "green", "blue"]):
        buf = io.BytesIO()
        Image.new("RGB", (50, 50), color).save(buf, "PNG")
        files[k] = ("a.png", buf.getvalue())
    assert "SOL-" in pub.post("/solicitar", data=f, files=files).text
    assert pub.post("/solicitar", data=f, files=files).status_code == 409
    with DB() as s:
        t = s.query(Item).filter_by(machine=a.id).one()
    assert "OF-12" in c.post("/vincular", data=dict(id=t.id, numero="OF-12")).text
    f = (
        dict.fromkeys(fields[hist], "Exemplo")
        | dict(equip=a.id, Data="2026-01-02", OS="001")
        | dict.fromkeys(costs, "12,35")
        | {"Número do chamado": "OF-12"}
    )
    assert "37,05" in c.post("/manutencao", data=f).text
    assert c.post("/manutencao", data=f).status_code == 409
    assert "37,05" not in pub.get("/?p=4").text
    assert "37,05" not in c.get("/?p=4&de=2026-02-01").text
    assert (
        c.post("/equipamento", data=b | dict(id=a.id, Posto="Novo local")).status_code
        == 200
    )
    assert "Novo local" in pub.get(url).text
    assert "37,05" in c.get("/?p=4&equip=" + a.id).text
    w = Workbook()
    w.active.append(fields[inv])
    w.active.append(list((b | {"VOID": "00078", "Número de série": "00099"}).values()))
    out = io.BytesIO()
    w.save(out)
    assert (
        "00078"
        in c.post("/importar", files={"planilha": ("x.xlsx", out.getvalue())}).text
    )
