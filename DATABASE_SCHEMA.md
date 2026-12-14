# Persistência
A revisão 4a782fbdfeaf define records com chave textual, discriminador kind, JSON body, versão otimista, datas UTC, índices únicos para chave de negócio, série por modelo e código aleatório de etiqueta. A mesma tabela suporta clientes, contratos, postos, ativos, etiquetas, campanhas, chamados, manutenções e lançamentos. Perfis e permissões básicas estão no código. A senha Argon2 fica em coluna separada.

links liga registros por origem, campo e destino com chaves estrangeiras. files liga conteúdo binário privado a um registro. audit guarda autor, alvo, ação, instante, estados e justificativa. sessions guarda hash da sessão, usuário, versão e expiração. receipts associa uma chave do usuário ao resultado de uma mutação. O status da fila manual acompanha o chamado. Identificadores históricos e certos campos no JSON têm integridade validada pelo serviço. Não editar JSON diretamente. Alembic deve ser usado para alterações estruturais.

Veja BACKUP_RECOVERY.md para cópia entre motores. Sem o esquema legado não existe garantia de compatibilidade com SIM-teste.
