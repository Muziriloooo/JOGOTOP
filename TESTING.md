# Evidências de validação local

Use o Python do ambiente virtual e execute os comandos na raiz do projeto.

- `npm run build` verifica TypeScript e gera o frontend. A compilação terminou com avisos de diretiva use client da biblioteca Lucide.
- `python -m pytest -q` usa um banco temporário. 11 testes passaram. Há aviso de depreciação do TestClient com httpx. Inclui importação XLSX, prévia sem gravação, zeros, QR decodificado com ZXing, PDFs individuais e múltiplos, fotos, idempotência, encaminhamento manual e resultado incerto, vínculo fictício, atendimento, peças e serviço na mesma OS, custo sem triplicação, transferência mantendo QR e histórico, campanha, duplicidade e conciliação. Também cobre perfil e anexo restrito, revogação, restauração, fórmulas, conflito de versão, análise financeira e status em lote.
- Para o teste de navegador instale Playwright no ambiente de testes com `python -m pip install playwright`. Use Chromium no PATH ou `python -m playwright install chromium`. Execute `python e2e.py` após o build. O cenário passou em Chromium Linux com servidor e banco temporários. Testou busca por VOID e série, envio móvel em 390 × 844 com três imagens, campanha local, recarga sem rede e sincronização após reconectar. Login, painel e inventário também foram inspecionados em 1440 × 960.
- Com TEST_POSTGRES_URL configurado no processo para um banco descartável vazio, execute `python check_postgres.py`. O teste cria tabelas e deixa os dados no destino. A cópia local via PostgreSQL empacotado para teste comparou 317 registros, 464 relações, três arquivos e um evento de auditoria. Não foram usados dados do protótipo.

O cenário integrado foi exercitado entre API e navegador. A leitura QR foi digital, a impressão foi validada em PDF e o número externo era fictício. Não houve teste em aparelho físico, impressão em papel, envio remoto, execução de BAT no Windows, auditoria completa WCAG, carga ou teste dos sete casos legados. Consulte TASKS.md.
