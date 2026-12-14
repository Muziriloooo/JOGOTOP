"""Teste real com Chromium, servidor e SQLite efêmeros."""

import os, tempfile, subprocess, sys, socket, time, shutil, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image

with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = dict(
        os.environ,
        SIM_MODE="demo",
        SIM_DEMO_DB="sqlite:///" + Path(d, "temp.db").as_posix(),
        SIM_BASE=url,
        PORT=str(port),
        SIM_TOTP_ADMIN="",
    )
    server = subprocess.Popen([sys.executable, "run.py"], env=env)
    try:
        for i in range(70):
            try:
                urllib.request.urlopen(url)
                break
            except OSError:
                time.sleep(0.15)
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.set_default_timeout(6000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.get_by_text("Acessar demonstração").click()
        page.locator("nav").get_by_text("Inventário", exact=True).click()
        search = page.get_by_placeholder("Pesquisar nesta tabela")
        for q in ["0001401", "DEMO-65301"]:
            search.fill(q)
            page.locator("tbody").get_by_text("SIM-000001").wait_for()
        page.locator("tbody button").first.click()
        page.get_by_text("Novo chamado").click()
        page.set_viewport_size(dict(width=390, height=844))
        page.locator("dialog").get_by_text("GTW 20", exact=True).wait_for()
        for k, v in [
            ("Nome", "Teste"),
            ("Telefone", "11999999999"),
            ("Descrição", "Falha E2E"),
            ("Acesso", "Portaria"),
        ]:
            page.locator('[name="' + k + '"]').fill(v)
        page.locator('[name="Tipo"]').select_option("Manutenção")
        page.locator('[name="Integração"]').select_option("Não")
        for i, color in enumerate(["red", "blue", "green"]):
            path = Path(d, str(i) + ".png")
            Image.new("RGB", (120, 150), color).save(path)
            page.get_by_label(
                [
                    "Equipamento completo *",
                    "Etiqueta do fabricante *",
                    "Item com problema *",
                ][i],
                exact=True,
            ).set_input_files(path)
        page.get_by_text("Revisar solicitação").click()
        page.get_by_text("Enviar ao SIM").click()
        page.locator("dialog").wait_for(state="detached")
        page.locator("dd").get_by_text("Falha E2E").wait_for()
        page.set_viewport_size(dict(width=1400, height=920))
        page.get_by_text("Inventário físico", exact=True).click()
        page.locator("tbody button").first.click()
        page.get_by_text("Baixar campanha").click()
        page.get_by_text("Campanha disponível", exact=False).wait_for()
        page.evaluate("navigator.serviceWorker.ready.then(()=>true)")
        page.context.set_offline(True)
        page.reload()
        page.locator(".fieldapp").get_by_text("Conferências").click()
        for k in ["Campanha", "Equipamento", "Posto"]:
            page.locator('[name="' + k + '"]').select_option(
                index=1 if k != "Equipamento" else 2
            )
        page.locator('[name="Resultado"]').select_option("Encontrado")
        page.get_by_text("Salvar", exact=True).click()
        page.get_by_text("Sincronização · 1 pendente(s)").wait_for()
        page.context.set_offline(False)
        page.get_by_text("Sincronizar", exact=True).click()
        page.get_by_text("Sincronização · 0 pendente(s)").wait_for()
        assert not errors, errors
        print("OK · busca, chamado móvel com fotos e sincronização offline")
    except Exception:
        print(page.locator("body").inner_text()[-1000:])
        raise
    finally:
        server.terminate()
        server.wait()
