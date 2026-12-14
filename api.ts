import { get, set, del, keys } from "idb-keyval";
export type Row = {
  id: string;
  kind: string;
  data: Record<string, any>;
  names: any;
  files: any[];
  author: string;
  created: string;
  version: number;
};
export const uid = () => crypto.randomUUID();
export async function api(path: string, p?: any) {
  const r = await fetch(
    "/api/" + path,
    p === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "X-SIM": "1",
            ...(p instanceof FormData
              ? {}
              : { "Content-Type": "application/json" }),
          },
          body: p instanceof FormData ? p : JSON.stringify(p),
        },
  );
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw Error(
      typeof err.detail == "string"
        ? err.detail
        : "Confira os dados e tente novamente",
    );
  }
  return r.headers.get("Content-Type")?.includes("application/json")
    ? r.json()
    : r.blob();
}
export async function download(path, p, name, preview = false) {
  const url = URL.createObjectURL(await api(path, p));
  const a = document.createElement("a");
  a.href = url;
  if (!preview) a.download = name;
  else a.target = "_blank";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 120000);
}
export function send({ form, data, files }) {
  const fd = new FormData();
  fd.set("data", JSON.stringify(data));
  for (let k in files) if (files[k]) fd.append("uploads", files[k], k);
  return api("save/" + form, fd);
}
export async function queue(item) {
  await set("op:" + item.data._key, item);
}
export async function pending(id) {
  const ops = [];
  for (let k of await keys())
    if (String(k).startsWith("op:")) {
      let v = await get(k);
      if (v.user === id) ops.push(v);
    }
  return ops;
}
export async function cache(state, campaign) {
  let expected = campaign.data.Esperados;
  let rows = state.rows
    .filter(
      (r) =>
        r.id === campaign.id ||
        expected.includes(r.id) ||
        (r.kind === "Etiquetas" && expected.includes(r.data.Equipamento)) ||
        ["Postos", "Modelos", "Categorias", "Fabricantes"].includes(r.kind),
    )
    .map((r) => {
      let data = {};
      for (let k of [
        "Nome",
        "Estado",
        "URL",
        "Equipamento",
        "VOID",
        "Série",
        "Posto",
        "Modelo",
        "Status",
        "Esperados",
        "Situação",
      ])
        if (k in r.data) data[k] = r.data[k];
      return { ...r, data, files: [] };
    });
  await set("cache", {
    ...state,
    rows,
    read: state.read.filter((k) =>
      [
        "Inventário",
        "Campanhas",
        "Conferências",
        "Transferências",
        "Manutenções",
      ].includes(k),
    ),
    write: state.write.filter((k) =>
      ["Conferências", "Transferências", "Manutenções"].includes(k),
    ),
    offline: true,
    expires: Date.now() + 86400000,
  });
}
export async function cached() {
  let c = await get("cache");
  if (c?.expires > Date.now()) return c;
  await del("cache");
  throw Error("Sem campanha local válida");
}
export async function compress(file: File) {
  if (file.size > 8388608) throw Error("Limite de 8 MB por foto");
  const img = await createImageBitmap(file);
  const c = document.createElement("canvas"),
    ratio = Math.min(1, 1920 / Math.max(img.width, img.height));
  c.width = img.width * ratio;
  c.height = img.height * ratio;
  c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
  img.close();
  return new Promise<Blob>((ok, fail) =>
    c.toBlob(
      (v) => (v ? ok(v) : fail(Error("Imagem inválida"))),
      "image/jpeg",
      0.9,
    ),
  );
}
