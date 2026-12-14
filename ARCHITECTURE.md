# Arquitetura
React, TypeScript e Vite geram dist. Inter, Lucide e jsQR são locais. CSS próprio e componentes compartilhados reduzem dependências. A aplicação usa fetch, tabelas HTML e campos controlados. Não usa TanStack, Tailwind ou Zod. A PWA compartilha autenticação, serviços e banco com a versão administrativa.

FastAPI serve a aplicação e expõe OpenAPI em /docs. GET /api/state monta uma visão filtrada por usuário. POST /api/save/{form} recebe multipart com data JSON, _key para idempotência, _id e _version para alterações e arquivos uploads identificados pelo nome do campo. Envie X-SIM igual a 1 nas mutações. schema.py descreve campos e perfis, domain.py valida referências e transições, finance.py calcula indicadores, documents.py cuida de arquivos e app.py controla autorização e transações.

SQLAlchemy com Alembic usa SQLite para demonstração e suporta PostgreSQL via psycopg. A consulta carrega registros em memória e faz paginação no navegador. Antes de operação em escala, mover busca e agregação para SQL com paginação de servidor, revisar concorrência, volume de fotos e limites de memória. Nenhum worker externo está ativo.
