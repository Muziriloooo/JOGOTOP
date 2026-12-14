import React, { useState } from "react";
import {
  Search,
  SlidersHorizontal,
  Columns3,
  FileSpreadsheet,
  FileText,
  Printer,
  ChevronRight,
  ChevronLeft,
  Plus,
  ArrowDownUp,
} from "lucide-react";
import { norm, date, money, label } from "./Forms";
import { download } from "./api";
export const columns = {
  Inventário: [
    "Código",
    "Modelo",
    "VOID",
    "Série",
    "Posto",
    "Status",
    "QR Code",
    "Custo acumulado",
    "Fabricante",
    "Categoria",
    "Cliente",
    "Contrato",
    "Filial",
    "Última manutenção",
    "Última conferência",
  ],
  Chamados: [
    "Protocolo",
    "Equipamento",
    "Descrição",
    "Tipo",
    "Fila",
    "Situação",
    "Data de registro",
    "Chamado oficial",
    "OS",
    "VOID",
    "Série",
    "Posto",
  ],
  Manutenções: [
    "Equipamento",
    "Serviço",
    "Técnico",
    "Data",
    "Resultado",
    "OS",
    "Componente",
    "Fornecedor",
  ],
  Custos: [
    "Equipamento",
    "Descrição",
    "Valor",
    "Situação",
    "Competência",
    "Categoria",
    "Fornecedor",
    "OS",
    "Contrato",
  ],
  Etiquetas: [
    "Código",
    "Equipamento",
    "Estado",
    "Responsável",
    "Lote",
    "Data de registro",
  ],
  Auditoria: [
    "Operação",
    "Registro",
    "Autor",
    "Data de registro",
    "Justificativa",
  ],
  Transferências: [
    "Equipamento",
    "Posto",
    "Destino",
    "Situação",
    "Motivo",
    "Data de registro",
  ],
  Campanhas: ["Nome", "Posto", "Situação", "Data de registro"],
  Conferências: [
    "Equipamento",
    "Campanha",
    "Posto",
    "Resultado",
    "Autor",
    "Data de registro",
  ],
  Divergências: [
    "Equipamento",
    "Posto",
    "Descrição",
    "Situação",
    "Data de registro",
  ],
  Usuários: ["Nome", "Login", "Perfil", "Ativo", "Posto"],
  Leituras: ["Equipamento", "Etiqueta", "Data de registro", "Autor"],
};
export function value(r, k, s) {
  if (["Código", "Protocolo"].includes(k)) return r.id;
  if (k == "Autor") return s.by[r.author]?.data.Nome || r.author;
  if (k == "Última conferência" || k == "Última manutenção")
    return s.last[k][r.id] || "—";
  if (k == "Data de registro") return date(r.created);
  if (k == "QR Code") return s.qrs[r.id] ? "Ativo" : "Sem QR";
  if (k.startsWith("Última")) return s.last[k][r.id] || "";
  let v = r.names[k] || r.data[k];
  if (typeof v == "string" && /^\d{4}-\d\d-\d\d$/.test(v))
    return v.split("-").reverse().join("/");
  return ["Valor", "Custo acumulado", "Aquisição", "Substituição"].includes(k)
    ? money(v)
    : Array.isArray(v)
      ? v.length
      : typeof v == "object"
        ? JSON.stringify(v)
        : v || "";
}
export function Badge({ v }) {
  let color = [
    "Operacional",
    "Pago",
    "Ativo",
    "Recebida",
    "Concluído",
    "Resolvida",
    "Liberado",
    "Instalada",
  ].includes(v)
    ? "green"
    : /Aguardando|Pendente|Solicitada|Aberto|Em manutenção/.test(v)
      ? "amber"
      : /Falha|Cancelad|Revogada|Baixado/.test(v)
        ? "red"
        : "blue";
  return <span className={"badge " + color}>{v || "—"}</span>;
}
export function Grid({
  kind,
  list,
  s,
  go,
  edit,
  print,
  notify,
  compact = false,
  issue = null,
  batch = null,
}) {
  let base =
    columns[kind] ||
    Object.keys(s.forms[kind] || {})
      .slice(0, 5)
      .concat("Data de registro");
  let [cols, C] = useState<string[]>(
      base.slice(0, compact ? 4 : kind == "Inventário" ? 7 : 6),
    ),
    [q, Q] = useState(""),
    [filters, F] = useState({}),
    [panel, P] = useState(""),
    [sort, O] = useState(""),
    [rev, V] = useState(1),
    [page, G] = useState(0),
    [size, Z] = useState(10),
    [sel, S] = useState<string[]>([]),
    [group, H] = useState("");
  let rows = list.filter(
    (r) =>
      (!q || norm(JSON.stringify([r.id, r.names, r.data])).includes(norm(q))) &&
      Object.entries(filters).every(([k, v]) => !v || value(r, k, s) == v),
  );
  if (sort)
    rows.sort(
      (a, b) =>
        rev *
        String(value(a, sort, s)).localeCompare(
          String(value(b, sort, s)),
          "pt-BR",
          { numeric: true },
        ),
    );
  let p = Math.min(page, Math.max(0, Math.ceil(rows.length / size) - 1)),
    shown = rows.slice(p * size, p * size + size);
  let targets = sel.length ? rows.filter((r) => sel.includes(r.id)) : rows,
    ids = targets.map((r) => r.id);
  let options = [
    ...new Set([...base, ...Object.keys(s.forms[kind] || {})]),
  ].filter(
    (k: string) =>
      !["Senha", "URL"].includes(k) &&
      (s.read.includes("Custos") ||
        !["Aquisição", "Substituição", "Custo acumulado"].includes(k)),
  );
  let grouping = group
    ? Object.entries(
        targets.reduce((acc, r) => {
          let f = value(r, group, s) || "Sem informação";
          acc[f] =
            (acc[f] || 0) +
            (kind == "Custos"
              ? ["Executado", "Pago", "Faturado"].includes(r.data.Situação) &&
                r.data.Categoria != "Insumos"
                ? Math.round(Number(r.data.Valor) * 100)
                : 0
              : 1);
          return acc;
        }, Object.create(null)),
      )
    : [];
  function exportTo(ext) {
    download("export/" + ext, { ids }, kind + "." + ext).catch((e) =>
      notify(e.message),
    );
  }
  return (
    <section className="table">
      {!compact && (
        <div className="tools">
          <div className="search">
            <Search />
            <input
              aria-label="Pesquisar nesta tabela"
              value={q}
              onChange={(e) => {
                Q(e.target.value);
                G(0);
              }}
              placeholder="Pesquisar nesta tabela"
            />
          </div>
          <button onClick={() => P(panel == "f" ? "" : "f")}>
            <SlidersHorizontal />
            Filtros
          </button>
          <button
            title="Colunas"
            aria-label="Colunas"
            onClick={() => P(panel == "c" ? "" : "c")}
          >
            <Columns3 />
          </button>
          {!s.offline && (
            <>
              <button disabled={!ids.length} onClick={() => exportTo("xlsx")}>
                <FileSpreadsheet />
                Excel
              </button>
              <button disabled={!ids.length} onClick={() => exportTo("pdf")}>
                <FileText />
                PDF
              </button>
              {["Inventário", "Etiquetas"].includes(kind) &&
                s.read.includes("Etiquetas") && (
                  <button
                    disabled={!ids.length}
                    onClick={() =>
                      print(
                        kind == "Etiquetas"
                          ? ids
                          : targets.map((r) => s.qrs[r.id]?.id).filter(Boolean),
                      )
                    }
                  >
                    <Printer />
                    Etiquetas
                  </button>
                )}
              {batch && sel.length > 0 && (
                <button onClick={() => batch(targets)}>Alterar status</button>
              )}
              {issue && (
                <button
                  disabled={!targets.some((r) => !s.qrs[r.id])}
                  onClick={() => issue(targets.filter((r) => !s.qrs[r.id]))}
                >
                  Gerar QR ausentes
                </button>
              )}
            </>
          )}
        </div>
      )}
      {panel == "c" && (
        <div className="tools">
          {options.map((k: string) => (
            <label key={k}>
              <input
                type="checkbox"
                checked={cols.includes(k)}
                onChange={() =>
                  C(
                    cols.includes(k)
                      ? cols.filter((x) => x != k)
                      : [...cols, k],
                  )
                }
              />
              {k}
            </label>
          ))}
        </div>
      )}
      {panel == "f" && (
        <div className="tools">
          {options
            .filter((k) =>
              [
                "Modelo",
                "Status",
                "Tipo",
                "Fornecedor",
                "Situação",
                "Estado",
                "Cliente",
                "Posto",
                "Filial",
                "Contrato",
                "Categoria",
                "Fila",
                "QR Code",
                "Campanha",
                "Componente",
              ].includes(k),
            )
            .map((k: string) => (
              <label key={k}>
                {k}
                <select
                  value={filters[k] || ""}
                  onChange={(e) => {
                    F({ ...filters, [k]: e.target.value });
                    G(0);
                  }}
                >
                  <option value="">Todos</option>
                  {[
                    ...new Set<string>(
                      list.map((r) => value(r, k, s)).filter(Boolean),
                    ),
                  ].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
            ))}
          <label>
            Agrupar por
            <select value={group} onChange={(e) => H(e.target.value)}>
              <option value="">Sem agrupamento</option>
              {base.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <button
            onClick={() => {
              F({});
              H("");
            }}
          >
            Limpar
          </button>
        </div>
      )}
      {group && (
        <div className="tools">
          {kind == "Custos" && <strong>Custo efetivo</strong>}
          {grouping.map(([f, n]: any) => (
            <span key={f}>
              {f} · {kind == "Custos" ? money(n / 100) : n}
            </span>
          ))}
        </div>
      )}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {!compact && (
                <th>
                  <input
                    type="checkbox"
                    aria-label="Selecionar filtrados"
                    checked={
                      !!rows.length && rows.every((r) => sel.includes(r.id))
                    }
                    onChange={(e) =>
                      S(e.target.checked ? rows.map((x) => x.id) : [])
                    }
                  />
                </th>
              )}
              {cols.map((k) => (
                <th key={k}>
                  <button
                    onClick={() => {
                      O(k);
                      V(sort == k ? -rev : 1);
                    }}
                  >
                    {k}
                    {sort == k && <ArrowDownUp />}
                  </button>
                </th>
              ))}
              <th />
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.id} onClick={() => go(r.id)}>
                {!compact && (
                  <td onClick={(e) => e.stopPropagation()}>
                    <input
                      aria-label={"Selecionar " + r.id}
                      type="checkbox"
                      checked={sel.includes(r.id)}
                      onChange={(e) =>
                        S(
                          e.target.checked
                            ? [...sel, r.id]
                            : sel.filter((x) => x != r.id),
                        )
                      }
                    />
                  </td>
                )}
                {cols.map((k, i) => {
                  let v = value(r, k, s);
                  return (
                    <td key={k} title={String(v)}>
                      {i == 0 ? (
                        <button className="link">{v || r.id}</button>
                      ) : [
                          "Fila",
                          "Situação",
                          "Estado",
                          "Status",
                          "Resultado",
                          "QR Code",
                        ].includes(k) ? (
                        <Badge v={v} />
                      ) : (
                        v || "—"
                      )}
                    </td>
                  );
                })}
                <td>
                  <ChevronRight />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!shown.length && <p className="empty">Nenhum registro encontrado.</p>}
      {!compact && (
        <div className="tools">
          <span>
            {sel.length ? ids.length + " selecionados · " : ""}
            {rows.length} registros
          </span>
          <div style={{ flex: 1 }} />
          <select
            aria-label="Registros por página"
            value={size}
            onChange={(e) => {
              Z(+e.target.value);
              G(0);
            }}
          >
            {[10, 25, 50, 100].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
          <button aria-label="Anterior" disabled={!p} onClick={() => G(p - 1)}>
            <ChevronLeft />
          </button>
          {p + 1} / {Math.ceil(rows.length / size) || 1}
          <button
            aria-label="Próxima"
            disabled={(p + 1) * size >= rows.length}
            onClick={() => G(p + 1)}
          >
            <ChevronRight />
          </button>
        </div>
      )}
    </section>
  );
}
