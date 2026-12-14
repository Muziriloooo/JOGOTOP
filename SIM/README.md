# SIM · Inventário de Maquinário

Aplicação independente em Python, FastAPI, Jinja e SQLite ou PostgreSQL. Não requer Node.js. Não copie o banco da versão antiga.

## Windows

1. Instale Python 3.12 de 64 bits com a opção **Add Python to PATH**. Extraia todo o ZIP em uma pasta gravável. Não execute dentro do ZIP.
2. Para testar com 12 máquinas fictícias, dê dois cliques em **demonstracao.bat**. Para começar com banco vazio, use **iniciar.bat**. O primeiro uso instala dependências pela internet. Mantenha o CMD aberto. Se necessário, abra http://localhost:8010. Use Ctrl+C para encerrar antes de trocar de banco.
3. No primeiro acesso local, escolha o usuário administrador e uma senha de pelo menos 12 caracteres. Cada banco tem sua própria conta. Em Configurações o primeiro administrador pode cadastrar os demais membros da equipe. Todos os membros acessam os quatro módulos. Somente o primeiro administra contas e consulta a auditoria.
4. Em caso de erro a janela aguarda uma tecla. Verifique Python, conexão e porta 8010. Não envie arquivos .env ou bancos para suporte.

## Operação

Em Inventário cadastre a máquina e clique no nome para editá-la. O sistema atribui código e QR únicos. Baixe o modelo de importação e preencha os campos na ordem original. Formate VOID, série e CEP como Texto antes de digitar ou use máscara de zeros no Excel. Zeros já perdidos não são reconstruídos. Até 2.000 linhas na primeira aba, sem fórmulas. VOID repetido ou série repetida por fabricante bloqueiam o lote inteiro. A exportação inclui os campos do modelo filtrados, sem arquivos ou IDs internos.

Em QR Codes e etiquetas, use PNG ou PDF, ou marque várias máquinas e imprima o PDF em A4. Reimprimir preserva o código. Para testar localmente clique em Formulário. O link público contém um token aleatório e permite ver os dados cadastrais necessários e enviar solicitações. Quem tiver uma cópia do QR terá esse acesso. Não compartilhe etiquetas sem autorização. Custos, histórico, anexos e comentários internos exigem sessão administrativa.

Envie fotos distintas do equipamento, etiqueta e defeito, mais a foto específica para Kärcher. Até 8 MB cada em JPEG, PNG ou WebP. PDF opcional. A atualidade e o conteúdo das fotos exigem conferência humana. Em Chamados, abra o protocolo, copie os dados, baixe os arquivos e encaminhe pelo canal autorizado. Registre o número oficial em Vincular manualmente. Nenhuma requisição é enviada ao formulário externo ou ao Bitrix24.

Em Histórico de manutenção escolha a máquina, o período e Filtrar. Registre um atendimento consolidado por OS, informando o número do chamado quando disponível. Na ausência de OS, use um chamado único. Informe zero nos componentes sem despesa. Valores são acumulados em centavos. Identificadores incorretos ou diferentes para a mesma despesa exigem revisão humana. A troca de cliente e posto não muda os vínculos.

## Dados, segurança e implantação

O arquivo sim.db guarda os registros, fotos e documentos. A demonstração usa demo.db. Execute backup.bat para a base principal. Para a demonstração, com o servidor parado, defina SIM_DATABASE=sqlite:///demo.db no CMD antes de executar backup.bat. Guarde as cópias em local cifrado e restrito. Para restaurar SQLite, pare o servidor, preserve a base atual e valide uma cópia em outro diretório antes de substituir o arquivo. Para PostgreSQL instale pg_dump e use pg_restore em banco separado. Teste recuperação com TI.

Para usar logotipo autorizado coloque static/logo.png. Copie .env.example para .env para configurar endereço e banco. O servidor escuta somente em 127.0.0.1. Localhost no celular aponta para o próprio celular. Antes de imprimir etiquetas reais, TI deve configurar um domínio HTTPS permanente acessível aos aparelhos, proxy reverso no servidor, SIM_URL sem barra final, SIM_DATABASE com driver postgresql+psycopg e SIM_INITIAL_PASSWORD de pelo menos 12 caracteres para a conta inicial admin. Remova o segredo após criação. Não exponha o modo de cadastro inicial local. Os parâmetros SIM_FORM_URL e SIM_BITRIX_URL são somente reservas para homologação futura. Não coloque credenciais neles.

Antes de produção validar domínio, proteção de dados pessoais, perfis, retenção, antivírus para anexos, backups, concorrência e limites por IP. Filtros de PDF são básicos. Busca e somatórios em memória são apropriados para bases pequenas. Sem publicação corporativa ou integração externa.

## Teste

No Python do ambiente virtual, instale requirements-dev.txt e execute python -m pytest -q testes.py. O cenário usa banco temporário e dados fictícios. Valida cadastro e duplicidade, leitura digital de QR extraído do PDF e PNG, formulário público, fotos obrigatórias, reenvio, vínculo manual, custos, filtro temporal, troca de posto, preservação do histórico e importação Excel. Para iniciar em Linux execute python run.py demo após instalar requirements.txt.
