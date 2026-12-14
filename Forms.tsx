import { del } from "idb-keyval";
import React, { useState, useEffect, useRef } from "react";
import { X, Upload, Download, Printer, Camera, Image } from "lucide-react";
import { api, send, uid, queue, compress, download } from "./api";
export const norm = (s) =>
  String(s ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
export const date = (s) =>
  s
    ? new Date(s).toLocaleString("pt-BR", {
        dateStyle: "short",
        timeStyle: "short",
      })
    : "—";
export const label = (r) =>
  r
    ? r.data.Nome && !r.data.Equipamento
      ? r.data.Nome + " · " + r.id
      : r.id +
        " · " +
        (r.names.Modelo || r.data.Descrição || r.data.Equipamento || r.kind)
    : "—";
export const money = (v) =>
  v == null || v === ""
    ? "Não informado"
    : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export function Modal({ title, close, children }) {
  let ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current.showModal();
  }, []);
  return (
    <dialog ref={ref} aria-label={title} onCancel={close}>
      <header>
        <h2>{title}</h2>
        <button aria-label="Fechar" onClick={close}>
          <X />
        </button>
      </header>
      <article>{children}</article>
    </dialog>
  );
}
export function Summary({ data }) {
  return (
    <dl>
      {Object.entries(data).map(
        ([k, v]: any) =>
          v != null &&
          v !== "" && (
            <div key={k}>
              <dt>{k}</dt>
              <dd>
                {typeof v == "object"
                  ? JSON.stringify(v)
                  : [
                        "Aquisição",
                        "Substituição",
                        "Valor",
                        "Custo acumulado",
                        "Novo orçamento",
                      ].includes(k)
                    ? money(v)
                    : String(v)}
              </dd>
            </div>
          ),
      )}
    </dl>
  );
}
function UploadBox({ title, type, put, error, stored }) {
  let [file, F] = useState(stored || null),
    [url, U] = useState("");
  useEffect(() => {
    if (!file) {
      U("");
      return;
    }
    let u = URL.createObjectURL(file);
    U(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  async function read(e) {
    let f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    try {
      put(null, true);
      let v = type == "photo" ? await compress(f) : f;
      F(v);
      put(v, false);
    } catch (err) {
      error("Falha na leitura. Use imagem válida ou PDF até 8 MB.");
      put(null, false);
      F(null);
    }
  }
  return (
    <div className="upload">
      {title}
      <div className="row">
        {file ? (
          <>
            {type == "photo" ? <img src={url} alt={title} /> : file.name}
            <button
              type="button"
              onClick={() => {
                F(null);
                put(null, false);
              }}
            >
              <X />
              Remover
            </button>
          </>
        ) : (
          <>
            {type == "photo" && (
              <label className="btn">
                <Camera />
                Câmera
                <input
                  hidden
                  type="file"
                  capture="environment"
                  accept="image/*"
                  onChange={read}
                />
              </label>
            )}
            <label className="btn">
              <Upload />
              Selecionar
              <input
                hidden
                type="file"
                aria-label={title}
                accept={type == "photo" ? "image/*" : "application/pdf"}
                onChange={read}
              />
            </label>
          </>
        )}
      </div>
    </div>
  );
}
export function Editor({ spec, state, done, close }) {
  let { form, r, initial = {} } = spec,
    fields = state.forms[form],
    ticket = form == "Chamados";
  let [data, D] = useState<any>({
      _key: uid(),
      Quantidade: form == "Etiquetas" ? "1" : "",
      ...r?.data,
      ...initial,
      _id: r?.id,
      _kind: r?.kind,
      _version: r?.version,
    }),
    [files, F] = useState(spec.stored || {}),
    [busy, B] = useState(false),
    [error, E] = useState(""),
    [review, R] = useState(false),
    [processing, P] = useState(0);
  if (form == "Inventário") {
    let model = state.rows.find((x) => x.id == data.Modelo);
    let category = state.rows.find((x) => x.id == model?.data.Categoria);
    fields = { ...fields };
    for (let n of (category?.data["Campos personalizados"] || "").split(","))
      if (n.trim()) fields["Extra · " + n.trim()] = { type: "text" };
  }
  let asset = state.rows.find((x) => x.id == data.Equipamento);
  function change(k, v) {
    D((prev) => ({
      ...prev,
      [k]: v,
      ...(k == "Tipo" && v == "Manutenção" ? { Quantidade: "" } : {}),
    }));
  }
  const context =
    asset &&
    Object.fromEntries(
      [
        "Cliente",
        "Contrato",
        "Filial",
        "Posto",
        "Categoria",
        "Modelo",
        "Fabricante",
        "Série",
        "VOID",
        "Endereço",
        "CEP",
      ].map((f) => [f, asset.names[f] || asset.data[f] || "Não informado"]),
    );
  async function submit(e) {
    e.preventDefault();
    E("");
    if (spec.pending && !asset)
      return E("Equipamento indisponível. Confira suas permissões.");
    if (ticket && !review) {
      if (
        !files["Equipamento completo"] ||
        !files["Item com problema"] ||
        (!data["Exceção de etiqueta"] &&
          (!files["Etiqueta do fabricante"] ||
            (norm(asset?.names.Fabricante).includes("karcher") &&
              !files["Etiqueta Kärcher"])))
      )
        return E("Confira as fotos obrigatórias.");
      R(true);
      e.currentTarget.closest("dialog").scrollTop = 0;
      return;
    }
    B(true);
    try {
      let item = {
        form,
        files:
          ticket && !norm(asset?.names.Fabricante).includes("karcher")
            ? { ...files, "Etiqueta Kärcher": null }
            : files,
        user: state.id,
        data: { ...data, _assetVersion: asset?.version },
      };
      if (!navigator.onLine || state.offline) {
        if (!["Conferências", "Transferências", "Manutenções"].includes(form))
          throw Error("Operação exige conexão");
        await queue(item);
        done(null, "Salvo neste dispositivo. Sincronização pendente.");
      } else {
        let result = await send(item);
        if (spec.pending) await del("op:" + item.data._key);
        done(
          result.id,
          ticket
            ? "Protocolo SIM " +
                result.id +
                " registrado localmente. Sem envio ao Bitrix24."
            : "Registro salvo",
        );
      }
    } catch (err) {
      E(err.message);
      B(false);
    }
  }
  const amount = Object.keys(files).filter((k) => files[k]).length;
  return (
    <Modal
      title={ticket ? "Solicitação de manutenção ou insumos" : form}
      close={close}
    >
      <form onSubmit={submit}>
        {ticket && (
          <p>
            Confira a identificação e a localização. Informe em observações quem
            acompanhará o técnico. Os contatos serão usados para o atendimento.
          </p>
        )}
        {spec.pending && asset && (
          <>
            <p>
              Revise a máquina e a localização antes de confirmar a versão
              atual. As fotos serão mantidas.
            </p>
            <Summary data={context} />
          </>
        )}
        {ticket && asset && <Summary data={context} />}
        {review ? (
          <>
            <h3>Revise os dados antes de enviar</h3>
            <Summary
              data={Object.fromEntries(
                Object.keys(fields).map((f) => [f, data[f]]),
              )}
            />
            <p>{amount} arquivo(s) para envio ao SIM.</p>
            <button type="button" onClick={() => R(false)}>
              Voltar e corrigir
            </button>
          </>
        ) : (
          <div className="grid">
            {Object.entries(fields).map(([k, d]: any) => {
              let t = d.type,
                ref = typeof t == "string" && t.startsWith("@"),
                v = data[k] || "";
              if (
                (k == "Etiqueta Kärcher" &&
                  !norm(asset?.names.Fabricante).includes("karcher")) ||
                (ticket && k == "Quantidade" && data.Tipo != "Insumos") ||
                (["Aquisição", "Substituição"].includes(k) &&
                  !state.read.includes("Custos"))
              )
                return null;
              const title =
                k +
                (d.required ||
                (ticket &&
                  k.startsWith("Etiqueta") &&
                  !data["Exceção de etiqueta"])
                  ? " *"
                  : "");
              if (["photo", "pdf"].includes(t))
                return (
                  <React.Fragment key={k}>
                    {ticket && k == "Equipamento completo" && (
                      <p className="full">
                        Envie 3 fotos atuais e distintas. Para etiqueta ausente
                        ou ilegível, registre a exceção para conferência
                        administrativa. {amount} arquivo(s) selecionado(s).
                      </p>
                    )}
                    <UploadBox
                      title={title}
                      type={t}
                      stored={files[k]}
                      error={E}
                      put={(file, start) => {
                        P((n) => n + (start ? 1 : -1));
                        F((prev) => ({ ...prev, [k]: file }));
                      }}
                    />
                  </React.Fragment>
                );
              let options = ref
                ? state.rows
                    .filter(
                      (x) =>
                        x.kind == t.slice(1) &&
                        (!["Chamado", "Manutenção"].includes(k) ||
                          x.data.Equipamento == asset?.id),
                    )
                    .map((x) => [x.id, label(x)])
                : Array.isArray(t)
                  ? t.map((x) => [x, x])
                  : null;
              let props = {
                required: d.required,
                value: v,
                onChange: (e) => change(k, e.target.value),
                name: k,
                disabled: !!(
                  (r && form == "Inventário" && k == "Posto") ||
                  (k == "Equipamento" && initial.Equipamento)
                ),
              };
              return (
                <label key={k} className={t == "area" ? "full" : ""}>
                  {title}
                  {options ? (
                    <select {...props}>
                      <option value="">Selecione</option>
                      {options.map(([id, n]) => (
                        <option key={id} value={id}>
                          {n}
                        </option>
                      ))}
                    </select>
                  ) : t == "area" ? (
                    <textarea {...props} />
                  ) : (
                    <input
                      {...props}
                      type={t == "money" ? "text" : t}
                      step="any"
                      placeholder={
                        t == "money"
                          ? "0,00"
                          : k == "Bloquear módulos"
                            ? "Nomes separados por vírgula"
                            : ""
                      }
                    />
                  )}
                </label>
              );
            })}
            {((r && ["Inventário", "Custos"].includes(form)) ||
              (form == "Inventário" && data.Status == "Baixado")) && (
              <label className="full">
                Justificativa *
                <input
                  required
                  value={data._reason || ""}
                  onChange={(e) => change("_reason", e.target.value)}
                />
              </label>
            )}
          </div>
        )}
        <footer>
          {error && <div role="alert">{error}</div>}
          {busy && <progress />}
          <button type="button" onClick={close}>
            Cancelar
          </button>
          <button className="primary" disabled={busy || processing > 0}>
            {ticket
              ? review
                ? "Enviar ao SIM"
                : "Revisar solicitação"
              : "Salvar"}
          </button>
        </footer>
      </form>
    </Modal>
  );
}
export function Print({ ids, close }) {
  let [err, E] = useState("");
  return (
    <Modal title="Impressão de etiquetas" close={close}>
      <p>
        {ids.length} etiqueta(s). Use escala de 100%. Não fixe etiquetas de
        demonstração.
      </p>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          let data = Object.fromEntries(new FormData(e.currentTarget));
          try {
            await download(
              "labels",
              { ...data, ids, a4: !!data.a4 },
              "etiquetas.pdf",
              true,
            );
          } catch (e) {
            E(e.message);
          }
        }}
      >
        <div className="grid">
          <label>
            Formato (mm)
            <select name="size" defaultValue="60x40">
              {["40x25", "50x30", "60x40", "80x50", "100x60"].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          {["margin", "gap", "copies"].map((k, i) => (
            <label key={k}>
              {["Margem A4 (mm)", "Espaçamento (mm)", "Cópias"][i]}
              <input
                type="number"
                required
                min={i == 2 ? 1 : 0}
                name={k}
                defaultValue={[10, 3, 1][i]}
              />
            </label>
          ))}
        </div>
        <label>
          <input type="checkbox" name="a4" defaultChecked /> Folha A4
        </label>
        <p role="alert">{err}</p>
        <button className="primary">
          <Printer />
          Visualizar PDF
        </button>
      </form>
    </Modal>
  );
}
export function Importer({ s, done }) {
  let [policy, Y] = useState("Novos");
  const types = [
    "Inventário",
    "Clientes",
    "Filiais",
    "Contratos",
    "Postos",
    "Fabricantes",
    "Modelos",
    "Manutenções",
    "Custos",
    "Chamados",
  ].filter((k) => s.write.includes(k));
  let [k, K] = useState(types[0]),
    [sheet, S] = useState(null),
    [map, M] = useState([]),
    [file, F] = useState(null),
    [result, R] = useState(null),
    [err, E] = useState(""),
    [busy, B] = useState(false);
  let fields = Object.keys(s.forms[k] || {})
    .filter((f) => !["photo", "pdf"].includes(s.forms[k][f].type))
    .concat(
      k == "Inventário"
        ? [
            "Código SIM",
            "Versão",
            "Cliente",
            "Contrato",
            "Filial",
            "Fabricante",
            "Categoria",
            "Endereço",
            "CEP",
          ]
        : k == "Chamados"
          ? ["Chamado oficial", "OS"]
          : [],
    );
  async function preview(f, i = 0) {
    E("");
    S(null);
    R(null);
    F(f);
    let fd = new FormData();
    fd.set("file", f);
    fd.set("index", String(i));
    try {
      let x = await api("sheet", fd);
      S(x);
      M(
        x.rows[0].map(
          (h) => fields.find((f) => norm(f) == norm(h).replace("*", "")) || "",
        ),
      );
    } catch (e) {
      E(e.message);
    }
  }
  async function load(confirm) {
    B(true);
    E("");
    try {
      let res = await api("import/" + k, {
        confirm,
        policy,
        rows: sheet.rows
          .slice(1)
          .map((row) =>
            Object.fromEntries(
              map.map((f, i) => [f, row[i] ?? ""]).filter(([f]) => f),
            ),
          ),
      });
      R(res);
      if (confirm && !res.errors.length) {
        S(null);
        done(null, res.ids.length + " registros importados");
      }
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <section>
      <h2>Importar registros</h2>
      <p>
        Por padrão, somente novos registros. Identificadores devem ser texto.
        Corrija todas as pendências antes de confirmar.
      </p>
      <div className="row">
        <select
          aria-label="Cadastro"
          value={k}
          onChange={(e) => {
            K(e.target.value);
            S(null);
            Y("Novos");
          }}
        >
          {types.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <a className="btn" href={"/api/model/" + k}>
          <Download />
          Modelo Excel
        </a>
        <label className="btn primary">
          <Upload />
          Selecionar XLSX ou CSV
          <input
            hidden
            type="file"
            accept=".xlsx,.csv"
            onChange={(e) => preview(e.target.files[0])}
          />
        </label>
      </div>
      <label>
        Tratamento de registros existentes
        <select
          value={policy}
          onChange={(e) => {
            Y(e.target.value);
            R(null);
          }}
        >
          <option value="Novos">Bloquear duplicidades</option>
          <option value="Ignorar">
            Ignorar cadastros e VOID já existentes
          </option>
          {k == "Inventário" && (
            <option value="Atualizar">Atualizar por código SIM e versão</option>
          )}
        </select>
      </label>
      {sheet && (
        <>
          <p>
            {sheet.rows.length - 1} linha(s) · {file.name}
          </p>
          <select
            aria-label="Planilha"
            onChange={(e) => preview(file, e.target.selectedIndex)}
          >
            {sheet.names.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {map.map((f, i) => (
                    <th key={i}>
                      {sheet.rows[0][i]}
                      <select
                        value={f}
                        onChange={(e) => {
                          map[i] = e.target.value;
                          M([...map]);
                          R(null);
                        }}
                      >
                        <option value="">Ignorar</option>
                        {fields.map((x) => (
                          <option key={x}>{x}</option>
                        ))}
                      </select>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {sheet.rows.slice(1).map((row, j) => (
                  <tr key={j}>
                    {row.map((v, i) => (
                      <td key={i}>
                        <input
                          value={v}
                          onChange={(e) => {
                            row[i] = e.target.value;
                            S({ ...sheet });
                            R(null);
                          }}
                        />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {result && (
            <>
              <p>
                {result.ids.length - result.changes.length} novos ·{" "}
                {result.changes.length} atualizações · {result.ignored}{" "}
                ignorados · {result.errors.length} erros
              </p>
              {result.changes.map(([id, d]) => (
                <p key={id}>
                  {id} ·{" "}
                  {Object.entries(d)
                    .map(([k, v]: any) => k + " " + v.join(" → "))
                    .join(" · ")}
                </p>
              ))}
              <p role="alert">{result.errors.join(" • ")}</p>
            </>
          )}
          <button
            className="primary"
            disabled={busy}
            onClick={() => load(result?.errors.length === 0)}
          >
            {result?.errors.length === 0 ? "Confirmar importação" : "Validar"}
          </button>
        </>
      )}
      <p role="alert">{err}</p>
    </section>
  );
}
