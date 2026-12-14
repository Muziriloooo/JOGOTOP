document.addEventListener("submit", async (e) => {
  const form = e.target;
  if (form.method != "post") return;
  e.preventDefault();
  const btn = form.querySelector("button");
  btn.disabled = true;
  let error = form.querySelector("[role=alert]") || document.createElement("p");
  error.role = "alert";
  error.textContent = "Processando…";
  form.append(error);
  try {
    const res = await fetch(form.action, {
      method: "POST",
      headers: { "X-SIM": "1" },
      body: new FormData(form),
    });
    if (res.redirected) {
      location.assign(res.url);
      return;
    }
    const text = await res.text();
    const doc = new DOMParser().parseFromString(text, "text/html");
    if (!res.ok)
      throw Error(
        doc.querySelector("[role=alert]")?.textContent ||
          "Falha no envio. Verifique a conexão, o tamanho dos arquivos e tente novamente.",
      );
    document.querySelector("main").replaceWith(doc.querySelector("main"));
    window.scrollTo(0, 0);
  } catch (err) {
    error.textContent = err.message;
    btn.disabled = false;
  }
});
document.querySelectorAll(".copy").forEach(
  (btn) =>
    (btn.onclick = async () => {
      try {
        await navigator.clipboard.writeText(
          btn.parentElement.querySelector("pre").textContent,
        );
        btn.textContent = "Dados copiados";
      } catch {
        btn.textContent = "Selecione e copie o texto acima";
      }
    }),
);
const all = document.querySelector("#all");
if (all) {
  all.onchange = () =>
    document
      .querySelectorAll("[name=sel]")
      .forEach((c) => (c.checked = all.checked));
  document.querySelector("#batch").onclick = (e) => {
    const ids = Array.from(
      document.querySelectorAll("[name=sel]:checked"),
      (c) => c.value,
    );
    if (ids.length) window.open("/?doc=pdf&ids=" + ids.join(","), "_blank");
    else e.target.textContent = "Selecione as etiquetas para imprimir";
  };
}
