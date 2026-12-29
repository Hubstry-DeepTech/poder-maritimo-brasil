/* Metodologia: data da última atualização e tabela de cobertura geradas dos arquivos
   publicados (sem dados embutidos à mão). Texto dos dados entra por textContent. */
(function () {
  "use strict";
  const NOMES = { BRA: "Brasil", GBR: "Reino Unido", USA: "Estados Unidos", JPN: "Japão", CHN: "China", WLD: "Mundo" };
  const CONJUNTOS = {
    frota_bandeira: "Frota sob bandeira (total)",
    bandeira_propriedade: "Bandeira × propriedade",
    poder_naval: "Poder naval",
    indicadores: "Indicadores do WDI",
  };
  const $ = (id) => document.getElementById(id);
  const el = (tag, texto, attrs) => {
    const e = document.createElement(tag);
    if (texto !== undefined) e.textContent = texto;
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    return e;
  };
  function dataHora(iso) {
    if (!iso) return "não registrada";
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? String(iso)
      : d.toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "long", timeStyle: "short" }) + " (horário de Brasília)";
  }
  /* Data de coleta de cada fonte; vazio em publicações anteriores a esse campo. */
  function coletaPorFonte(coletas) {
    const nomes = { wdi: "Banco Mundial", unctad: "UNCTAD", crisher_souva: "Power at Sea" };
    const partes = Object.keys(nomes).filter((k) => coletas && coletas[k]).map((k) =>
      nomes[k] + " em " + new Date(coletas[k]).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }));
    return partes.length ? " Por fonte: " + partes.join("; ") + "." : "";
  }
  /* Um ano conta como coberto se a linha tiver ao menos um valor numérico. */
  function temValor(l) {
    return Object.entries(l).some(([k, v]) => typeof v === "number" && k !== "ano" && k !== "cow" && k !== "ordem");
  }
  async function iniciar() {
    try {
      const meta = await (await fetch("dados/metadados.json", { cache: "no-cache" })).json();
      $("meta-atualizacao").textContent = "Dados exportados em " + dataHora(meta.atualizado_em)
        + ". Última coleta bem-sucedida: " + dataHora(meta.ultima_coleta) + "."
        + coletaPorFonte(meta.coleta_por_fonte);
      const t = el("table");
      const cab = el("tr");
      ["Conjunto", "País", "Primeiro ano", "Último ano", "Anos com dado"].forEach((c) => cab.appendChild(el("th", c, { scope: "col" })));
      const thead = el("thead"); thead.appendChild(cab); t.appendChild(thead);
      const corpo = el("tbody");
      for (const [nome, rotulo] of Object.entries(CONJUNTOS)) {
        let linhas = await (await fetch("dados/" + nome + ".json", { cache: "no-cache" })).json();
        if (nome === "frota_bandeira") linhas = linhas.filter((l) => l.total_frota);
        const porPais = {};
        for (const l of linhas) {
          if (!temValor(l)) continue;
          (porPais[l.pais_iso3] = porPais[l.pais_iso3] || new Set()).add(l.ano);
        }
        for (const iso of Object.keys(NOMES)) {
          if (!porPais[iso]) continue;
          const anos = [...porPais[iso]].sort((a, b) => a - b);
          const r = el("tr");
          [rotulo, NOMES[iso], anos[0], anos[anos.length - 1], anos.length].forEach((v, i) =>
            r.appendChild(el(i === 0 ? "th" : "td", String(v), i === 0 ? { scope: "row" } : {})));
          corpo.appendChild(r);
        }
      }
      t.appendChild(corpo);
      $("t-cobertura").appendChild(t);
    } catch (e) {
      $("meta-atualizacao").textContent = "Os dados ainda não foram publicados ou não puderam ser carregados.";
    }
  }
  document.addEventListener("DOMContentLoaded", iniciar);
})();
