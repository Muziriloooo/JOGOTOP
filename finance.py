"""Indicadores em centavos. Os períodos consideram a competência, inclusive nas extremidades."""

from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo
from datetime import datetime


def cents(v):
    return int(Decimal(v) * 100)


def reais(n):
    return "R$ " + format(n // 100, ",").replace(",", ".") + f",{n % 100:02}"


def pct(amount, v):
    if not v or not Decimal(v):
        return "Não informado"
    return (
        str(
            (Decimal(amount) / Decimal(v)).quantize(
                Decimal(".01"), rounding=ROUND_HALF_UP
            )
        ).replace(".", ",")
        + "%"
    )


def analysis(rows, asset, begin, end):
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    year = str(today.year)
    month = today.isoformat()[:7]
    last = date(today.year - (today.month < 12), today.month % 12 + 1, 1).isoformat()
    costs = defaultdict(int)
    failures = defaultdict(list)
    history = []
    quotes = []
    for r in rows.values():
        b = r.body
        if b.get("Equipamento") != asset.id:
            continue
        if r.kind == "Custos":
            value = cents(b["Valor"])
            when = b["Competência"]
            if b["Categoria"] == "Insumos":
                continue
            if b["Situação"] in ("Executado", "Faturado", "Pago"):
                costs["Acumulado"] += value
                if when.startswith(year):
                    costs["Ano atual"] += value
                if when.startswith(month):
                    costs["Mês atual"] += value
                if last <= when <= today.isoformat():
                    costs["Últimos 12 meses"] += value
                if begin <= when <= end:
                    costs["Custo efetivo"] += value
                    costs[
                        "Peças"
                        if b["Categoria"] == "Peças"
                        else "Serviços"
                        if b["Categoria"] in ("Mão de obra", "Serviços terceirizados")
                        else "Outros"
                    ] += value
            elif begin <= when <= end and b["Situação"] in ("Orçado", "Aprovado"):
                costs[b["Situação"]] += value
        elif r.kind == "Manutenções" and begin <= b["Data"] <= end:
            history.append(b)
            if b.get("Componente"):
                failures[b["Componente"].strip().casefold()].append((b["Data"], r.id))
        elif r.kind == "Avaliações":
            quotes.append(r)
    metrics = {
        k: reais(costs[k])
        for k in [
            "Acumulado",
            "Mês atual",
            "Ano atual",
            "Últimos 12 meses",
            "Custo efetivo",
            "Peças",
            "Serviços",
            "Outros",
            "Orçado",
            "Aprovado",
        ]
    }
    metrics["Atendimentos no período"] = len(history)
    metrics["Média por atendimento"] = (
        reais(
            int(
                (Decimal(costs["Custo efetivo"]) / len(history)).quantize(
                    1, rounding=ROUND_HALF_UP
                )
            )
        )
        if history
        else "Sem atendimento"
    )
    hours = [
        Decimal(b["Indisponibilidade (h)"])
        for b in history
        if b.get("Indisponibilidade (h)")
    ]
    metrics["Indisponibilidade"] = (
        str(sum(hours)) + " h" + (" · parcial" if len(hours) < len(history) else "")
        if hours
        else "Não informada"
    )
    for f in ("Aquisição", "Substituição"):
        metrics[f] = (
            reais(cents(asset.body[f])) if asset.body.get(f) else "Não informado"
        )
        metrics["Acumulado / " + f] = pct(costs["Acumulado"], asset.body.get(f))
    if quotes:
        quote = max(quotes, key=lambda r: r.created).body
        metrics["Última avaliação"] = quote["Decisão"]
        metrics["Projetado com orçamento"] = reais(
            costs["Acumulado"] + cents(quote["Novo orçamento"])
        )
    repeats = []
    for component, events in failures.items():
        if len(events) < 2:
            continue
        events.sort()
        repeats.append(
            dict(
                component=component,
                ids=[i for _, i in events],
                days=[
                    (date.fromisoformat(right[0]) - date.fromisoformat(left[0])).days
                    for left, right in zip(events, events[1:])
                ],
            )
        )
    return dict(metrics=metrics, repeats=repeats)
