# SIM · Sistema de Inventário de Maquinário

**Versão nova sem Node.js** — [Abra a pasta SIM e consulte o manual](SIM/README.md). No Windows, use Python 3.12 e execute `SIM/demonstracao.bat` ou `SIM/iniciar.bat`.

## Versão anterior na raiz

Departamento de Manutenção de Maquinário · Grupo Souza Lima

Aplicação local para avaliação com dados fictícios. Sem publicação ou conexão ao Bitrix24. O repositório JOGOTOP inicialmente continha apenas um README. O arquivo SIM-teste.zip, o banco legado e os sete testes originais não estavam disponíveis. Esta implementação nova usa a especificação e as seis capturas fornecidas. Consulte [TASKS](TASKS.md) antes de avaliar o escopo entregue.

## Windows
Use Python 3.12 e Node.js 24 LTS disponíveis no PATH. Extraia o projeto numa pasta gravável. A primeira instalação precisa de internet para baixar pacotes.

1. Execute `instalar.bat`. Aguarde a conclusão da compilação e da migração.
2. Execute `iniciar.bat` e mantenha a janela aberta. Abra `http://localhost:8000` no mesmo computador. Altere PORT no .env se necessário.
3. Clique em **Acessar demonstração**. O administrador local inicial usa `admin` e `Demo-SIM-2026`. Esses dados são exclusivos de um banco demo novo. Não use dados reais.
4. Execute `testar.bat` para a suíte de API. Para encerrar o servidor, use Ctrl+C. Use `backup.bat` para cópia SQLite. Com o servidor parado e os fontes novos na pasta, `atualizar.bat` cria backup e reaplica dependências, build, migrações e testes. Ele não baixa código nem substitui o .env.

## Linux
Na raiz do projeto, com as mesmas versões de Python e Node disponíveis, execute

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements-dev.txt
    npm ci
    npm run build
    .venv/bin/python run.py

A inicialização aplica Alembic e popula um banco vazio em data/demo.db. As próximas execuções preservam os dados. O servidor escuta somente na interface local. Para editar com recarga rápida use também `npm run dev` em desenvolvimento. Para testar a PWA use sempre o build servido por run.py.

## Roteiro de avaliação
Abra Inventário e busque 0001401. Selecione a máquina, consulte Etiquetas e abra a etiqueta para imprimir. Em SIM Scanner, selecione o PNG pelo botão Galeria. Envie a solicitação usando fotos fictícias distintas. Em Chamados, selecione Vincular para registrar o número fictício. Em seguida use Registrar atendimento, Lançar custo e Relatório PDF. Para mover a máquina use Transferências e confirme cada estado em Movimentar. Crie uma campanha no novo posto em Inventário físico, baixe e confira pelo Scanner.

[Manuais por função](MANUAIS.md) · [Testes](TESTING.md) · [Operação e recuperação](BACKUP_RECOVERY.md) · [Homologação](HOMOLOGATION.md). Não exponha o servidor de demonstração à rede.
