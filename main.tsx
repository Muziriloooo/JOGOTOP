import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { del } from "idb-keyval";
import {
  LayoutDashboard,
  Boxes,
  Ticket,
  Settings2,
  Wrench,
  ArrowRightLeft,
  Wallet,
  Building2,
  QrCode,
  ClipboardCheck,
  ScanLine,
  FileUp,
  ChartColumn,
  Plug,
  Users,
  History,
  Search,
  Bell,
  Plus,
  Menu,
  ArrowRight,
  LogOut,
  ChevronRight,
  ChevronDown,
  Eye,
  EyeOff,
  User,
  LockKeyhole,
  ShieldCheck,
  Copy,
  Printer,
  Download,
  MapPin,
  CloudUpload,
  ListChecks,
  TriangleAlert,
  Package,
  BookOpen,
  Clock3,
  X,
  Tags,
  PackageSearch,
  FileText,
} from "lucide-react";
import "@fontsource-variable/inter/index.css";
import { api, pending, cache, cached, send, uid, download, Row } from "./api";
import { Reader } from "./Scanner";
import {
  Editor,
  Modal,
  Print,
  Summary,
  Importer,
  label,
  norm,
  money,
  date,
} from "./Forms";
import { Grid, Badge } from "./Table";
import machine from "./machine.svg";
import "./style.css";
const home = "Minha operação",
  inv = "Inventário",
  tickets = "Chamados",
  maint = "Manutenções",
  cost = "Custos",
  move = "Transferências",
  tags = "Etiquetas",
  camp = "Campanhas",
  checks = "Conferências",
  diff = "Divergências",
  scan = "Scanner",
  history = "Leituras",
  audit = "Auditoria";
const catalogs = [
  "Clientes",
  "Contratos",
  "Filiais",
  "Postos",
  "Fabricantes",
  "Modelos",
  "Categorias",
  "Fornecedores",
];
const icons = {
  [home]: LayoutDashboard,
  [inv]: Boxes,
  [tickets]: Ticket,
  [maint]: Wrench,
  [cost]: Wallet,
  [move]: ArrowRightLeft,
  Cadastros: Building2,
  [tags]: QrCode,
  [camp]: ClipboardCheck,
  [scan]: ScanLine,
  Importações: FileUp,
  Relatórios: ChartColumn,
  Integrações: Plug,
  Usuários: Users,
  [audit]: History,
  [checks]: ListChecks,
  [diff]: TriangleAlert,
  Avaliações: ChartColumn,
  Substituições: Package,
  Incidentes: ShieldCheck,
  [history]: Clock3,
};
const groups = {
  Operação: [
    home,
    inv,
    tickets,
    maint,
    cost,
    move,
    "Substituições",
    "Avaliações",
  ],
  Patrimônio: [tags, camp, checks, diff, scan, history],
  Gestão: [
    "Cadastros",
    "Importações",
    "Relatórios",
    "Integrações",
    "Usuários",
    audit,
    "Incidentes",
  ],
};
function Brand() {
  return (
    <div className="brand">
      <img src="/icon.png" alt="" />
      SIM
    </div>
  );
}
function Login({ start, info, msg }) {
  let [error, E] = useState(""),
    [show, S] = useState(false),
    [busy, B] = useState(false);
  async function enter(p) {
    B(true);
    try {
      await api("login", p);
      await start();
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <main className="login">
      <aside>
        <Brand />
        <div className="intro">
          <div className="eyebrow">GRUPO SOUZA LIMA</div>
          <h1>
            Sistema de Inventário
            <br />
            de Maquinário<span>.</span>
          </h1>
          <img src={machine} alt="Desenho técnico de lavadora de piso" />
        </div>
        <div className="dept">Departamento de Manutenção de Maquinário</div>
      </aside>
      <article>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            enter(Object.fromEntries(new FormData(e.currentTarget)));
          }}
        >
          <div className="wordmark">
            {info.marca ? (
              <img width="150" src="/marca.png" alt="Souza Lima" />
            ) : (
              "SOUZA LIMA"
            )}
          </div>
          <h2>Acesso ao sistema</h2>
          <p>Informe suas credenciais para entrar no SIM.</p>
          <label>
            Usuário
            <div className="field">
              <User />
              <input
                name="login"
                autoComplete="username"
                required
                placeholder="Seu usuário"
              />
            </div>
          </label>
          <label>
            Senha
            <div className="field">
              <LockKeyhole />
              <input
                name="password"
                autoComplete="current-password"
                required
                type={show ? "text" : "password"}
                placeholder="Sua senha"
              />
              <button
                aria-label="Mostrar senha"
                type="button"
                onClick={() => S(!show)}
              >
                {show ? <EyeOff /> : <Eye />}
              </button>
            </div>
          </label>
          {info.mfa && (
            <label>
              Código de verificação
              <input name="otp" />
            </label>
          )}
          <p role="alert">{error || msg}</p>
          <button className="primary" disabled={busy}>
            Entrar <ArrowRight />
          </button>
          {info.demo && !info.mfa && (
            <>
              <div className="divide">AMBIENTE LOCAL</div>
              <button
                disabled={busy}
                type="button"
                onClick={() =>
                  enter({ login: "admin", password: "Demo-SIM-2026" })
                }
              >
                <LayoutDashboard /> Acessar demonstração
              </button>
              <small>Dados fictícios · Sem envio ao Bitrix24</small>
            </>
          )}
        </form>
      </article>
    </main>
  );
}
function App() {
  let [campaign, Y] = useState(""),
    [state, T] = useState<any>(),
    [info, I] = useState<any>({}),
    [page, L] = useState(home),
    [modal, M] = useState<any>(),
    [msg, N] = useState(""),
    [drawer, D] = useState(false),
    [query, Q] = useState(""),
    [filter, F] = useState(""),
    [op, A] = useState([]),
    [online, O] = useState(navigator.onLine),
    [cat, C] = useState(false);
  function go(name, f = "") {
    L(name);
    F(f);
    Q("");
    D(false);
    M(null);
    window.scrollTo(0, 0);
  }
  function edit(form, r = null, initial = {}) {
    M({ form, r, initial });
  }
  async function start(first = true) {
    let data = await api("state").catch((e) => {
      if (!navigator.onLine) return cached();
      throw e;
    });
    T(data);
    A(await pending(data.id));
    if (first) {
      let code = location.pathname.split("/e/")[1];
      go(
        data.offline || location.hash == "#Scanner"
          ? scan
          : ["Supervisor", "Solicitante externo"].includes(data.role)
            ? inv
            : home,
      );
      if (code) {
        await lookup("/e/" + code, data);
        historyReplace();
      }
    }
  }
  useEffect(() => {
    api("info")
      .then(I)
      .catch(() => {});
    start().catch((e) => {
      if (e.message != "Entre novamente") N(e.message);
    });
    window.ononline = () => {
      O(true);
      start(false).catch((e) => N(e.message));
    };
    window.onoffline = () => O(false);
  }, []);
  useEffect(() => {
    if (msg) {
      let t = setTimeout(() => N(""), 8500);
      return () => clearTimeout(t);
    }
  }, [msg]);
  async function lookup(v, data = state) {
    try {
      let code = v.split("/e/")[1],
        id;
      if (code)
        id = data.offline
          ? data.rows.find(
              (r) =>
                r.data.URL?.endsWith("/e/" + code) &&
                r.data.Estado != "Revogada",
            )?.data.Equipamento
          : (await api("scan/" + encodeURIComponent(code))).id;
      else {
        let found = data.rows.filter(
          (r) =>
            r.kind == inv &&
            [r.id, r.data.VOID, r.data.Série].some(
              (x) => x && norm(x) == norm(v.trim()),
            ),
        );
        if (found.length > 1)
          throw Error("Mais de uma máquina. Consulte o inventário.");
        id = found[0]?.id;
      }
      if (!id) throw Error("Máquina não encontrada");
      if (campaign && data.rows.find((r) => r.id == id)?.kind == inv) {
        edit(checks, null, {
          Equipamento: id,
          Campanha: campaign,
          Posto: data.rows.find((r) => r.id == campaign)?.data.Posto,
        });
        return;
      }
      if (
        data.rows.find((r) => r.id == id)?.kind == inv &&
        data.write.includes(tickets) &&
        !data.offline
      )
        edit(tickets, null, { Equipamento: id, _qr: code });
      else go(id);
    } catch (e) {
      N(e.message);
    }
  }
  if (!state) return <Login info={info} start={start} msg={msg} />;
  let rows: Row[] = state.rows,
    by = Object.fromEntries(rows.map((r) => [r.id, r])),
    list = (kind) =>
      rows
        .filter((r) => r.kind == kind)
        .sort((a, b) => b.created.localeCompare(a.created)),
    can = (k) => state.write.includes(k),
    read = (k) => state.read.includes(k);
  let qrs = Object.fromEntries(
    list(tags)
      .filter((r) => r.data.Equipamento && r.data.Estado != "Revogada")
      .map((r) => [r.data.Equipamento, r]),
  );
  let last = { "Última manutenção": {}, "Última conferência": {} };
  for (let [k, t] of [
    ["Última manutenção", maint],
    ["Última conferência", checks],
  ])
    for (let r of list(t))
      last[k][r.data.Equipamento] ??= r.data.Data || date(r.created);
  let s = { ...state, by, qrs, last },
    limited = ["Supervisor", "Solicitante externo"].includes(state.role),
    current = by[page],
    kind = current?.kind || page;
  let alerts: [string, string, (r: Row) => boolean, any][] = [
    [
      "Solicitações recebidas",
      tickets,
      (r) => r.data.Situação == "Aberto",
      Ticket,
    ],
    ["Em manutenção", inv, (r) => r.data.Status == "Em manutenção", Wrench],
    [
      "Aguardando peças",
      inv,
      (r) => r.data.Status == "Aguardando peças",
      Clock3,
    ],
    [
      "Transferências pendentes",
      move,
      (r) => !["Recebida", "Cancelada"].includes(r.data.Situação),
      ArrowRightLeft,
    ],
    [
      "Aguardando encaminhamento",
      tickets,
      (r) => r.data.Fila == "Aguardando encaminhamento",
      Ticket,
    ],
    [
      "Divergências de inventário",
      diff,
      (r) => r.data.Situação == "Pendente",
      TriangleAlert,
    ],
    ["Sem QR Code", inv, (r) => !qrs[r.id], QrCode],
    ["Sem VOID", inv, (r) => !r.data.VOID, Tags],
    [
      "Série não confirmada",
      inv,
      (r) => r.data["Validação da série"] != "Confirmada",
      PackageSearch,
    ],
    ["Em galpão", inv, (r) => r.data.Status == "Em galpão", Building2],
    ["Reserva", inv, (r) => r.data.Status == "Reserva", Boxes],
    [
      "Falhas de integração",
      tickets,
      (r) => /Falha|incerto/.test(r.data.Fila),
      Plug,
    ],
  ];
  alerts = alerts.filter(
    ([n, k]) => read(k) && (n != "Sem QR Code" || read(tags)),
  );
  let alertList = (from, to) =>
    alerts.slice(from, to).map(([n, k, test, Icon]) => (
      <button key={n} onClick={() => go(k, n)}>
        <i>
          <Icon />
        </i>
        <span>{n}</span>
        <strong>{list(k).filter(test).length}</strong>
        <ChevronRight />
      </button>
    ));
  async function done(id, text) {
    M(null);
    N(text);
    try {
      await start(false);
      if (id) go(id);
    } catch (e) {
      N(text + " · " + e.message);
    }
  }
  async function logout() {
    try {
      await api("logout", {});
      await del("cache");
      historyReplace();
      Y("");
      T(null);
      M(null);
      N("");
    } catch {
      N("Conecte-se para encerrar a sessão.");
    }
  }
  function historyReplace() {
    window.history.replaceState(null, "", "/");
  }
  let print = (ids) =>
    ids.length ? M({ ids }) : N("Nenhuma etiqueta ativa na seleção.");
  function grid(k, l = list(k), compact = false) {
    return (
      <Grid
        key={k + filter}
        {...{
          kind: k,
          list: l,
          s,
          go,
          edit,
          print,
          notify: N,
          compact,
          batch: k == inv && can(inv) ? (items) => M({ batch: items }) : null,
          issue: k == inv && can(tags) ? (items) => M({ issue: items }) : null,
        }}
      />
    );
  }
  let allow = (k) =>
    read(k) ||
    k == scan ||
    (!limited &&
      ([home, "Relatórios"].includes(k) ||
        (k == "Cadastros" && catalogs.some(read)) ||
        (k == "Importações" && can(inv))));
  function nav(k) {
    let Icon = icons[k] || ChevronRight;
    return (
      <button
        className={kind == k ? "active" : ""}
        key={k}
        onClick={() => (k == "Cadastros" ? C(!cat) : go(k))}
      >
        <Icon />
        {k == camp ? "Inventário físico" : k == scan ? "SIM Scanner" : k}
        {k == "Cadastros" && <ChevronDown />}
      </button>
    );
  }
  let props = { s, go, edit, grid, print, notify: N };
  let result =
    query &&
    rows.filter(
      (r) =>
        r.kind != audit &&
        norm(JSON.stringify([r.id, r.names, r.data])).includes(norm(query)),
    );
  function heading(k, title) {
    return (
      <header>
        <h2>{title}</h2>
        <button className="link" onClick={() => go(k)}>
          Ver todos
          <ChevronRight />
        </button>
      </header>
    );
  }
  return (
    <div className={"layout " + (limited || page == scan ? "mobile" : "")}>
      <aside className={drawer ? "open" : ""}>
        <Brand />
        <nav>
          {Object.entries(groups).map(([g, items]) => (
            <React.Fragment key={g}>
              {items.some(allow) && <h4>{g}</h4>}
              {items.filter(allow).map((k) => (
                <React.Fragment key={k}>
                  {nav(k)}
                  {k == "Cadastros" && cat && catalogs.filter(read).map(nav)}
                </React.Fragment>
              ))}
            </React.Fragment>
          ))}
        </nav>
        <button onClick={logout}>
          <LogOut />
          Sair do sistema
        </button>
      </aside>
      {drawer && <div className="shade" onClick={() => D(false)} />}
      <main>
        <div className="top">
          <button className="menu" aria-label="Menu" onClick={() => D(true)}>
            <Menu />
          </button>
          <div className="search">
            <Search />
            <input
              value={query}
              placeholder="Buscar equipamento, VOID, série ou chamado"
              aria-label="Busca global"
              onChange={(e) => Q(e.target.value)}
            />
            {query && (
              <button aria-label="Limpar" onClick={() => Q("")}>
                <X />
              </button>
            )}
          </div>
          {info.demo && <span className="demo">Demonstração</span>}
          <button aria-label="Notificações" onClick={() => M({ alerts: true })}>
            <Bell />
          </button>
          <div className="avatar">{s.name[0]}</div>
          <div className="user">
            {s.name}
            <small>{s.role}</small>
          </div>
        </div>
        <article className="content">
          <div className="heading">
            <div>
              <div className="eyebrow">
                SOUZA LIMA &nbsp; / &nbsp; MANUTENÇÃO DE MAQUINÁRIO
              </div>
              <h1>
                {query
                  ? "Resultados da busca"
                  : current
                    ? current.id
                    : page == scan
                      ? "SIM Scanner"
                      : page == camp
                        ? "Inventário físico"
                        : page}
              </h1>
            </div>
            {!query && !current && (
              <div className="row">
                {page == home && (
                  <button onClick={() => go(scan)}>
                    <ScanLine />
                    Escanear QR
                  </button>
                )}
                {can(page == home ? tickets : page) && (
                  <button
                    className="primary"
                    onClick={() => edit(page == home ? tickets : page)}
                  >
                    <Plus />
                    {page == home || page == tickets
                      ? "Novo chamado"
                      : page == inv
                        ? "Cadastrar equipamento"
                        : page == tags
                          ? "Gerar lote"
                          : "Novo registro"}
                  </button>
                )}
              </div>
            )}
          </div>
          {filter && (
            <button onClick={() => go(page)}>
              {filter}
              <X />
            </button>
          )}
          {(!online || s.offline) && (
            <p>Modo offline · {op.length} operação(ões) pendente(s)</p>
          )}
          {query ? (
            <>
              {!result.length && <p>Nenhum resultado</p>}
              {s.read.map(
                (k) =>
                  result.some((r) => r.kind == k) && (
                    <div key={k}>
                      <h2>{k}</h2>
                      {grid(
                        k,
                        result.filter((r) => r.kind == k),
                      )}
                    </div>
                  ),
              )}
            </>
          ) : current ? (
            <Detail key={page} r={current} {...props} />
          ) : page == home ? (
            <>
              <section className="stats">{alertList(0, 4)}</section>
              <div className="dashboard">
                <div>
                  {read(tickets) && (
                    <section>
                      {heading(tickets, "Chamados recentes")}
                      {grid(tickets, list(tickets).slice(0, 6), true)}
                    </section>
                  )}
                  {read(maint) && (
                    <section>
                      {heading(maint, "Últimas manutenções")}
                      {grid(maint, list(maint).slice(0, 5), true)}
                    </section>
                  )}
                </div>
                <section className="alerts">
                  <header>
                    <h2>Acompanhamento</h2>
                  </header>
                  {alertList(4, 12)}
                </section>
              </div>
            </>
          ) : page == scan ? (
            <div className="fieldapp">
              {can(checks) && (
                <section>
                  <label>
                    Destino da leitura
                    <select
                      value={campaign}
                      onChange={(e) => Y(e.target.value)}
                    >
                      <option value="">
                        Identificar e solicitar manutenção
                      </option>
                      {list(camp)
                        .filter((c) => c.data.Situação == "Aberta")
                        .map((c) => (
                          <option key={c.id} value={c.id}>
                            Conferir · {c.data.Nome}
                          </option>
                        ))}
                    </select>
                  </label>
                </section>
              )}
              <Reader scan={lookup} />
              <div className="grid">
                {[inv, checks, move, maint].filter(can).map((k) => (
                  <button key={k} onClick={() => edit(k)}>
                    <Plus />
                    {k == inv ? "Cadastrar máquina" : k}
                  </button>
                ))}
                <button onClick={() => go(inv)}>
                  <Search />
                  Consultar patrimônio
                </button>
                {read(history) && (
                  <button
                    onClick={() => {
                      start(false).catch(() => {});
                      go(history);
                    }}
                  >
                    <History />
                    Leituras
                  </button>
                )}
              </div>
              <section>
                <h2>Sincronização · {op.length} pendente(s)</h2>
                <p>{online ? "Conectado" : "Sem conexão"}</p>
                {op.map((x) => (
                  <p key={x.data._key}>
                    {x.form} · {x.data.Equipamento}{" "}
                    <button
                      onClick={() =>
                        M({
                          form: x.form,
                          initial: x.data,
                          stored: x.files,
                          pending: true,
                        })
                      }
                    >
                      Revisar
                    </button>
                  </p>
                ))}
                <button
                  disabled={!online || !op.length}
                  onClick={async () => {
                    for (let item of op)
                      try {
                        await send(item);
                        await del("op:" + item.data._key);
                      } catch (e) {
                        N(e.message);
                        break;
                      }
                    await start(false).catch((e) => N(e.message));
                  }}
                >
                  <CloudUpload />
                  Sincronizar
                </button>
              </section>
              <h2>Minhas atividades</h2>
              {rows
                .filter((r) => r.author == s.id && r.kind != audit)
                .slice(-10)
                .reverse()
                .map((r) => (
                  <button key={r.id} onClick={() => go(r.id)}>
                    {r.kind} · {r.id}
                  </button>
                ))}
            </div>
          ) : page == "Importações" ? (
            <Importer s={s} done={done} />
          ) : page == "Relatórios" ? (
            <section>
              <h2>Selecione o relatório para filtrar e exportar</h2>
              <div className="grid">
                {s.read
                  .filter((k) => k != "Usuários")
                  .map((k) => (
                    <button key={k} onClick={() => go(k)}>
                      <FileText />
                      {k}
                    </button>
                  ))}
              </div>
            </section>
          ) : (
            <>
              {page == "Integrações" && (
                <section>
                  <h2>Bitrix24 · Desativado</h2>
                  <p>
                    Somente encaminhamento manual. Mapeamentos para homologação,
                    sem conexão externa. Não registre credenciais.
                  </p>
                  <button
                    onClick={() => go(tickets, "Aguardando encaminhamento")}
                  >
                    Abrir fila
                  </button>
                </section>
              )}
              {grid(
                page,
                list(page).filter(
                  alerts.find(([n]) => n == filter)?.[2] || (() => true),
                ),
              )}
            </>
          )}
        </article>
      </main>
      {modal?.form && (
        <Editor spec={modal} state={s} done={done} close={() => M(null)} />
      )}
      {modal?.ids && <Print ids={modal.ids} close={() => M(null)} />}
      {modal?.alerts && (
        <Modal title="Notificações" close={() => M(null)}>
          <div className="alerts">{alertList(0, 12)}</div>
        </Modal>
      )}
      {modal?.batch && (
        <Modal title="Alterar status" close={() => M(null)}>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              let f = new FormData(e.currentTarget);
              try {
                await api("status", {
                  versions: Object.fromEntries(
                    modal.batch.map((r) => [r.id, r.version]),
                  ),
                  ...Object.fromEntries(f),
                });
                done(null, "Status atualizado");
              } catch (e) {
                M(null);
                N(e.message);
              }
            }}
          >
            <p>
              Confirme a alteração de {modal.batch.length} equipamento(s).
              Limite de 200 por operação.
            </p>
            <label>
              Status
              <select name="status" required>
                {s.forms[inv].Status.type
                  .filter((t) => t != "Baixado")
                  .map((t) => (
                    <option key={t}>{t}</option>
                  ))}
              </select>
            </label>
            <label>
              Justificativa
              <textarea name="reason" required />
            </label>
            <button className="primary">Confirmar alteração</button>
          </form>
        </Modal>
      )}
      {modal?.issue && (
        <Modal title="Emitir etiquetas" close={() => M(null)}>
          <p>
            Gerar {modal.issue.length} etiquetas individuais para as máquinas
            sem QR?
          </p>
          <button
            onClick={async (e) => {
              e.currentTarget.disabled = true;
              try {
                let ids = [];
                for (let r of modal.issue)
                  ids.push(
                    (
                      await send({
                        form: tags,
                        data: {
                          _key: "issue-" + r.id + "-" + r.version,
                          Equipamento: r.id,
                          Quantidade: "1",
                          Responsável: s.name,
                        },
                        files: {},
                      })
                    ).id,
                  );
                await start(false);
                print(ids);
              } catch (e) {
                N(e.message);
                M(null);
                await start(false);
              }
            }}
          >
            Gerar e imprimir
          </button>
        </Modal>
      )}
      {msg && (
        <div className="toast" role="status" onClick={() => N("")}>
          {msg}
        </div>
      )}
    </div>
  );
}
function Detail({ s, r, go, edit, grid, print, notify }) {
  const [tab, U] = useState("Dados gerais"),
    [start, B] = useState(""),
    [end, E] = useState("");
  let k = r.kind,
    b = r.data,
    id = r.id,
    can = (x) => s.write.includes(x),
    limited = ["Supervisor", "Solicitante externo"].includes(s.role);
  let related = s.rows.filter(
    (x) =>
      x.id != id &&
      [
        x.data.Equipamento,
        x.data.Reserva,
        x.data.Campanha,
        x.data.Chamado,
        x.data.Manutenção,
        x.data.Fornecedor,
        x.data.Posto,
        x.data.Registro,
      ].includes(id),
  );
  let files = [r, ...related].flatMap((x) => x.files);
  let tabs = [
    "Dados gerais",
    ...[
      tickets,
      maint,
      cost,
      move,
      "Substituições",
      checks,
      diff,
      tags,
      "Avaliações",
      audit,
      inv,
    ].filter(
      (t) =>
        s.read.includes(t) &&
        ((k == inv && t != inv) || related.some((x) => x.kind == t)),
    ),
    ...(files.length ? ["Documentos"] : []),
    "Linha do tempo",
  ];
  let data = {
    ...b,
    ...r.names,
    "Data de registro": date(r.created),
    "Registrado por": s.by[r.author]?.data.Nome || r.author,
  };
  delete data.Esperados;
  delete data["Posições iniciais"];
  let stats = related.filter((x) => x.kind == checks),
    found = stats.filter((x) => x.data.Resultado != "Não localizado"),
    pendingIds = b.Esperados?.filter(
      (i) => !stats.some((x) => x.data.Equipamento == i),
    );
  let costs = related.filter(
    (x) =>
      x.kind == cost &&
      (!start || x.data.Competência >= start) &&
      (!end || x.data.Competência <= end),
  );
  let [analysis, J] = useState(null);
  useEffect(() => {
    let valid = true;
    if (tab == cost && k == inv && !s.offline)
      api("finance/" + id + "?begin=" + start + "&end=" + end)
        .then((x) => {
          if (valid) J(x);
        })
        .catch((e) => notify(e.message));
    return () => {
      valid = false;
    };
  }, [tab, id, start, end, s.rows]);
  let actions = s.actions[k] || [];
  if (k == tags && b.Estado == "Revogada") actions = [];
  if (k == camp && b.Situação == "Encerrada") actions = [];
  if (k == tickets && (limited || s.role == "Técnico")) actions = [];
  if (k == diff && !["Administrador", "Coordenador"].includes(s.role))
    actions = [];
  return (
    <>
      <div className="row">
        <button onClick={() => go(k)}>Voltar para {k}</button>
        {b.Equipamento && s.by[b.Equipamento] && (
          <button onClick={() => go(b.Equipamento)}>{b.Equipamento}</button>
        )}
        {can(k) &&
          [
            ...catalogs,
            inv,
            cost,
            "Usuários",
            "Integrações",
            "Substituições",
          ].includes(k) && <button onClick={() => edit(k, r)}>Editar</button>}
        {can(k) &&
          actions.map((a) => (
            <button key={a} onClick={() => edit(a, r)}>
              {a == "Etiqueta" ? "Atualizar etiqueta" : a}
            </button>
          ))}
        {k == inv &&
          [tickets, maint, cost, move, tags, checks, "Avaliações"]
            .filter(can)
            .map((f) => (
              <button
                className={f == tickets ? "primary" : ""}
                key={f}
                onClick={() => edit(f, null, { Equipamento: id })}
              >
                <Plus />
                {f == tickets ? "Novo chamado" : f}
              </button>
            ))}
        {k == tickets && can(maint) && b.Tipo != "Insumos" && (
          <button
            onClick={() =>
              edit(maint, null, {
                Equipamento: b.Equipamento,
                Chamado: id,
                OS: b.OS,
              })
            }
          >
            Registrar atendimento
          </button>
        )}
        {k == maint && can(cost) && (
          <button
            onClick={() =>
              edit(cost, null, {
                Equipamento: b.Equipamento,
                Manutenção: id,
                Chamado: b.Chamado,
                OS: b.OS,
              })
            }
          >
            Lançar custo
          </button>
        )}
        {k == tickets && !limited && can(k) && s.role != "Técnico" && (
          <button
            onClick={() =>
              api("manual/" + id, {})
                .then((x) => navigator.clipboard.writeText(x.text))
                .then(() => notify("Informações copiadas"))
                .catch(() => notify("Cópia indisponível"))
            }
          >
            <Copy />
            Copiar para encaminhamento
          </button>
        )}
        {k == camp && b.Situação == "Aberta" && can(checks) && (
          <>
            <button
              onClick={() =>
                edit(checks, null, { Campanha: id, Posto: b.Posto })
              }
            >
              Conferir máquina
            </button>
            <button
              onClick={() =>
                cache(s, r).then(() =>
                  notify(
                    "Campanha disponível offline neste dispositivo por 24 horas",
                  ),
                )
              }
            >
              <Download />
              Baixar campanha
            </button>
          </>
        )}
        {!s.offline && (
          <button
            onClick={() =>
              download("export/pdf", { ids: [id] }, id + ".pdf").catch((e) =>
                notify(e.message),
              )
            }
          >
            <Download />
            Relatório PDF
          </button>
        )}
      </div>
      {k == tickets && (
        <p>Protocolo SIM · {b.Fila}. Integração automática desativada.</p>
      )}
      <div className="tabs">
        {tabs.map((t) => (
          <button key={t} className={tab == t ? "on" : ""} onClick={() => U(t)}>
            {t}
          </button>
        ))}
      </div>
      {tab == "Dados gerais" ? (
        <section>
          <h2>
            {k == inv ? "Passaporte do equipamento" : k} · {id}
          </h2>
          {k == tags && b.Estado != "Revogada" && (
            <div className="row">
              <img
                width="180"
                src={"/api/qr/" + id + ".png"}
                alt="QR da etiqueta"
              />
              <button onClick={() => print([id])}>
                <Printer />
                Imprimir
              </button>
              {["png", "svg"].map((e) => (
                <a
                  className="btn"
                  key={e}
                  download
                  href={"/api/qr/" + id + "." + e}
                >
                  {e.toUpperCase()}
                </a>
              ))}
            </div>
          )}
          {k == camp && (
            <>
              <Summary
                data={{
                  Esperados: b.Esperados.length,
                  Encontrados: found.length,
                  Pendentes: pendingIds.length,
                  Excedentes: stats.filter((x) => x.data.Excedente).length,
                  Conferência: b.Esperados.length
                    ? Math.round(
                        (100 * (1 - pendingIds.length / b.Esperados.length)) /
                          b.Esperados.length,
                      ) + "%"
                    : "—",
                }}
              />
              <details>
                <summary>Máquinas pendentes</summary>
                {grid(inv, pendingIds.map((i) => s.by[i]).filter(Boolean))}
              </details>
            </>
          )}
          <Summary data={data} />
        </section>
      ) : tab == "Documentos" ? (
        <section>
          {files.map((f) => (
            <a className="btn" key={f.id} href={"/api/file/" + f.id}>
              <Download />
              {f.name}
            </a>
          ))}
        </section>
      ) : tab == "Linha do tempo" ? (
        <section>
          {related
            .sort((a, b) => b.created.localeCompare(a.created))
            .map((x) => (
              <p key={x.id}>
                {date(x.created)} ·{" "}
                <button className="link" onClick={() => go(x.id)}>
                  {x.kind} · {x.data.Operação || x.id}
                </button>
              </p>
            ))}
        </section>
      ) : (
        <>
          {tab == cost && (
            <section>
              <div className="row">
                <label>
                  De
                  <input
                    type="date"
                    value={start}
                    onChange={(e) => B(e.target.value)}
                  />
                </label>
                <label>
                  Até
                  <input
                    type="date"
                    value={end}
                    onChange={(e) => E(e.target.value)}
                  />
                </label>
              </div>
              {analysis && (
                <>
                  <Summary data={analysis.metrics} />
                  {analysis.repeats.map((group) => (
                    <p key={group.component}>
                      Reincidência em {group.component} · {group.ids.length}{" "}
                      registros · intervalos em dias {group.days.join(", ")}{" "}
                      {group.ids.map((i) => (
                        <button className="link" key={i} onClick={() => go(i)}>
                          {i}
                        </button>
                      ))}
                    </p>
                  ))}
                </>
              )}
              <small>
                Somente lançamentos registrados. O histórico pode estar
                incompleto.
              </small>
            </section>
          )}
          {grid(
            tab,
            tab == cost ? costs : related.filter((x) => x.kind == tab),
          )}
        </>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
