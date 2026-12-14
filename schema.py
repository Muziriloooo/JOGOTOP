"""Metadados comuns da API, planilhas e formulários. * obrigatório, @ relação."""

ADMIN = "Administrador"
COORD = "Coordenador"
OFFICE = "Administrativo de manutenção"
TECH = "Técnico"
SUP = "Supervisor"
AUD = "Auditor"
EXT = "Solicitante externo"
roles = [ADMIN, COORD, OFFICE, TECH, SUP, AUD, EXT]
states = "Operacional|Em manutenção|Aguardando diagnóstico|Aguardando orçamento|Aguardando aprovação|Aguardando peças|Em fornecedor|Em transporte|Em transferência|Em galpão|Reserva|Emprestado|Indisponível|Não localizado|Aguardando baixa|Baixado"
yes = "Sim|Não"
asset = "Equipamento*:@Inventário;"
location = "Cliente:@Clientes;Contrato:@Contratos;Filial:@Filiais;Posto:@Postos"
notes = ";Observações:area"
defs = {
    "Clientes": "Nome*;Identificação",
    "Filiais": "Nome*;Cidade;UF",
    "Contratos": "Nome*;Cliente*:@Clientes;Filial*:@Filiais",
    "Postos": "Nome*;Contrato*:@Contratos;Endereço;CEP;Cidade;UF;Acesso;Integração:"
    + yes
    + ";Horários;Tipo:Posto|Galpão|Fornecedor|Técnico"
    + notes,
    "Fabricantes": "Nome*",
    "Categorias": "Nome*;Subcategorias;Campos personalizados",
    "Modelos": "Nome*;Fabricante*:@Fabricantes;Categoria*:@Categorias;Referência;Dados técnicos:area;Foto:photo;Manual:pdf"
    + notes,
    "Fornecedores": "Nome*;Identificação;Contato comercial;Especialidade;Fabricantes atendidos;Região",
    "Inventário": "Modelo*:@Modelos;Posto*:@Postos;Status*:"
    + states
    + ";VOID;Patrimônio:Confirmado|Ausente|Ilegível|Pendente;Série;Validação da série:Confirmada|Não localizada|Danificada|Ilegível|Pendente;Subcategoria;Ano;Descrição:area;Localização interna;Galpão;Responsável operacional;Voltagem;Potência;Horímetro:number;Alimentação;Bateria;Capacidade;Referência;Informações complementares:area;Aquisição:money;Data de aquisição:date;Substituição:money;Garantia:date;Condição;Foto:photo;Foto VOID:photo;Foto da etiqueta:photo;Documento:pdf"
    + notes,
    "Chamados": asset
    + "Tipo*:Manutenção|Insumos;Nome*;Telefone*:tel;Descrição*:area;Quantidade:number;Equipamento completo*:photo;Etiqueta do fabricante:photo;Item com problema*:photo;Etiqueta Kärcher:photo;Exceção de etiqueta:Ausente|Ilegível;Foto adicional:photo;Arquivo:pdf;Acesso*;Integração*:"
    + yes
    + ";Divergência de localização"
    + notes,
    "Manutenções": asset
    + "Chamado:@Chamados;OS;Técnico*;Data*:date;Início:time;Fim:time;Conclusão:date;Tipo:Corretiva|Preventiva|Inspeção;Componente;Defeito;Diagnóstico*:area;Serviço*:area;Peças;Testes;Condição final;Antes:photo;Depois:photo;Fornecedor:@Fornecedores;Orçamento;Garantia:date;Indisponibilidade (h):number;Pendências;Aceite;Resultado*:Liberado|Liberado com observações|Aguardando peças|Necessita novo atendimento|Encaminhado para fornecedor|Necessita avaliação de substituição|Não localizado"
    + notes,
    "Custos": asset
    + "Item único*;Categoria*:Peças|Mão de obra|Serviços terceirizados|Componentes|Frete|Deslocamento|Outros|Insumos;Descrição*;Valor*:money;Situação*:Orçado|Aprovado|Executado|Faturado|Pago|Cancelado|Estornado;Chamado:@Chamados;Manutenção:@Manutenções;OS;Fornecedor:@Fornecedores;Orçamento;Nota fiscal;Documento:pdf;Competência*:date;Vencimento:date;Pagamento:date",
    "Avaliações": asset
    + "Novo orçamento*:money;Disponibilidade de peças;Estimativa futura:money;Parecer*:area;Decisão*:Reparar|Substituir|Aguardar avaliação",
    "Transferências": asset + "Destino*:@Postos;Motivo*;Condição;Foto:photo" + notes,
    "Substituições": asset
    + "Reserva*:@Inventário;Motivo*;Retirada*:date;Entrega:date;Previsão de retorno:date;Retorno:date;Responsáveis*",
    "Campanhas": "Nome*;" + location + ";Categoria:@Categorias;Galpão",
    "Conferências": "Campanha*:@Campanhas;"
    + asset
    + "Posto*:@Postos;Resultado*:Encontrado|Não localizado|Encontrado em outro local|QR Code danificado|VOID ausente|Série divergente;Foto:photo"
    + notes,
    "Divergências": "Campanha:@Campanhas;Equipamento:@Inventário;Posto*:@Postos;Descrição*:area;Foto:photo",
    "Etiquetas": "Equipamento:@Inventário;Quantidade*:number;Responsável*",
    "Usuários": "Nome*;Login*;Senha:password;Perfil*:"
    + "|".join(roles)
    + ";Ativo*:"
    + yes
    + ";"
    + location
    + ";Bloquear módulos;Somente leitura:"
    + yes
    + ";Ocultar finanças:"
    + yes,
    "Integrações": "Nome*;Ambiente*:Desativado|Em homologação;Método*:Manual|Formulário|API;Mapeamento de campos:area;Mapeamento de listas:area;Regras de anexos:area",
    "Incidentes": "Descrição*:area;Providências*:area",
}
commands = {
    "Vincular": "Chamado oficial*;OS;ID Bitrix24;Situação*:Aberto|Em atendimento|Concluído|Cancelado",
    "Encaminhamento": "Fila*:Aguardando encaminhamento|Aguardando conferência|Falha recuperável|Falha permanente|Resultado incerto;Motivo*",
    "Movimentar": "Situação*:Autorizada|Em transporte|Recebida|Cancelada|Com divergência;Responsável*;Observações:area;Evidência:photo",
    "Etiqueta": "Estado*:Distribuída|Associada|Instalada|Conferida|Danificada|Extraviada|Revogada;Equipamento:@Inventário;Evidência:photo;Motivo*",
    "Conciliar": "Parecer*:area",
    "Encerrar": "Observações:area",
}
actions = {
    "Chamados": ["Vincular", "Encaminhamento"],
    "Transferências": ["Movimentar"],
    "Etiquetas": ["Etiqueta"],
    "Divergências": ["Conciliar"],
    "Campanhas": ["Encerrar"],
}
finance = {"Custos", "Avaliações"}
catalog = list(defs)[:8]


def parse(s):
    out = {}
    for spec in s.split(";"):
        name, _, kind = spec.partition(":")
        out[name.rstrip("*")] = {
            "type": kind.split("|") if "|" in kind else kind or "text",
            "required": name.endswith("*"),
        }
    return out


forms = {k: parse(v) for k, v in (defs | commands).items()}


def permissions(user):
    role = user.body["Perfil"]
    read = set(defs) | {"Auditoria", "Leituras"}
    write = set(defs)
    if role != ADMIN:
        read -= {"Usuários", "Integrações", "Incidentes"}
        write &= read
    if role in (TECH, SUP, EXT) or user.body.get("Ocultar finanças") == "Sim":
        read -= finance
        read.discard("Auditoria")
    if role == TECH:
        write = {
            "Manutenções",
            "Conferências",
            "Divergências",
            "Transferências",
            "Etiquetas",
            "Chamados",
        }
    if role in (SUP, EXT):
        read = {"Inventário", "Chamados"}
        write = {"Chamados"}
    if role == AUD or user.body.get("Somente leitura") == "Sim":
        write = set()
    blocked = set(map(str.strip, user.body.get("Bloquear módulos", "").split(",")))
    read -= blocked
    return read, write & read
