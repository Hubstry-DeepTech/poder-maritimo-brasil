/* Poder Marítimo Brasileiro: painéis estáticos (PMB-DASHBOARD-01).
   Lê só arquivos de site/dados/ (sem credenciais, sem acesso ao BigQuery).
   Regras de visualização: um eixo por gráfico; cor fixa por país (nunca por posição);
   legenda para duas ou mais séries e rótulo direto quando há até quatro; ausência de
   dado vira lacuna no gráfico e "sem dado" na tabela, nunca zero. Todo texto vindo dos
   dados entra por textContent, nunca como HTML. */
(function () {
  "use strict";

  const PAISES = [
    { iso: "BRA", nome: "Brasil", de: "do Brasil", cor: "--s-bra", ponto: "circle" },
    { iso: "GBR", nome: "Reino Unido", de: "do Reino Unido", cor: "--s-gbr", ponto: "rect" },
    { iso: "USA", nome: "Estados Unidos", de: "dos Estados Unidos", cor: "--s-usa", ponto: "triangle" },
    { iso: "JPN", nome: "Japão", de: "do Japão", cor: "--s-jpn", ponto: "rectRot" },
    { iso: "CHN", nome: "China", de: "da China", cor: "--s-chn", ponto: "star" },
    { iso: "WLD", nome: "Mundo (referência)", cor: "--s-wld", ponto: "line", tracejado: true },
  ];
  const TIPOS_NAVIO = {
    "1": "Petroleiros", "2": "Graneleiros", "3": "Carga geral",
    "4": "Porta-contêineres", "5": "Outros tipos",
  };
  const CORES_TIPOS = ["--s-bra", "--s-gbr", "--s-usa", "--s-jpn", "--s-chn"];

  const MEDIDAS_FROTA = {
    pct_mundo: { rotulo: "% da frota mundial (porte bruto)", fmt: "pct" },
    mil_tpb: { rotulo: "mil toneladas de porte bruto (TPB)", fmt: "num" },
    mil_gt: { rotulo: "mil toneladas de arqueação bruta (GT)", fmt: "num" },
    navios: { rotulo: "navios", fmt: "int" },
  };
  const NOTA_SEM_SSBN = "Soma a frota-base e, desde 1955, os navios anfíbios. Não inclui os submarinos de mísseis balísticos, "
    + "que a base registra em variável separada (afeta Estados Unidos, Reino Unido e China).";
  // Universo da medida, sempre visível acima do gráfico (os rótulos curtos não o trazem).
  const UNIVERSO_SEM_SSBN = "Não inclui submarinos de mísseis balísticos.";
  const MEDIDAS_NAVAL = {
    participacao_tonelagem_mundial: { rotulo: "% da tonelagem naval mundial", fmt: "pct", escala: 100, universo: UNIVERSO_SEM_SSBN, nota: NOTA_SEM_SSBN },
    tonelagem_total: { rotulo: "toneladas", fmt: "num", universo: UNIVERSO_SEM_SSBN, nota: NOTA_SEM_SSBN },
    navios_total: { rotulo: "navios", fmt: "int", universo: UNIVERSO_SEM_SSBN, nota: NOTA_SEM_SSBN },
    navy_strength: { rotulo: "tonelagem² ÷ número de navios", fmt: "dec",
      universo: "Medida dos autores. Inclui submarinos de mísseis balísticos.",
      nota: "Medida dos autores: tonelagem total ao quadrado dividida pelo número de navios. Ao contrário das séries de tonelagem e de número de navios deste painel, inclui os submarinos de mísseis balísticos." },
    navios_acima_10mil_t: { rotulo: "navios acima de 10 mil t (contagem-base, sem anfíbios)", fmt: "int",
      nota: "Série bigship10k: contagem-base dos autores, sem navios anfíbios. A base também traz a série que inclui anfíbios (opção ao lado); os universos diferem e uma não substitui a outra." },
    navios_acima_10mil_t_com_anfibios: { rotulo: "navios acima de 10 mil t (base + anfíbios)", fmt: "int",
      nota: "Série bigships10k_grandtotal: contagem-base dos autores mais navios anfíbios. Difere da contagem-base em parte das observações; uma não substitui a outra." },
    porta_avioes: { rotulo: "porta-aviões", fmt: "int",
      nota: "Classificação dos autores. A base registra três porta-aviões britânicos em 1906 e um dos Estados Unidos em 1912, antes da entrada em serviço do HMS Argus, primeiro navio com convés de voo de comprimento integral (1918), e do USS Langley (1922). "
        + "Uma possível explicação é a contagem retrospectiva de cascos convertidos depois, hipótese não confirmada pelos autores. "
        + "Brasil: desde 2019 a base conta um navio de assalto anfíbio e nenhum porta-aviões; a Marinha do Brasil denomina o Atlântico Navio-Aeródromo Multipropósito desde novembro de 2020." },
    submarinos_diesel: { rotulo: "submarinos convencionais", fmt: "int" },
    submarinos_nucleares_ataque: { rotulo: "submarinos nucleares de ataque", fmt: "int" },
  };
  const INDICADORES = [
    ["conectividade_linhas_regulares", "Conectividade às linhas regulares de navegação", "índice da UNCTAD, máximo de 2004 = 100", "dec"],
    ["trafego_conteineres_teu", "Tráfego portuário de contêineres", "TEU (contêineres de 20 pés)", "num"],
    ["transporte_pct_importacoes_servicos", "Transporte nas importações de serviços comerciais", "% das importações de serviços comerciais", "pct"],
    ["transporte_pct_exportacoes_servicos", "Transporte nas exportações de serviços comerciais", "% das exportações de serviços comerciais", "pct"],
    ["indice_dependencia", "Diferença entre as participações do transporte nas importações e nas exportações de serviços comerciais (todos os modais)", "pontos percentuais", "dec"],
    ["comercio_pct_pib", "Comércio de bens e serviços", "% do PIB", "pct"],
    ["exportacoes_usd", "Exportações de bens e serviços", "US$ correntes", "num"],
    ["pib_usd", "Produto Interno Bruto (PIB)", "US$ correntes", "num"],
    ["gasto_militar_pct_pib", "Gasto militar", "% do PIB", "pct"],
    ["gasto_militar_usd", "Gasto militar", "US$ correntes", "num"],
    ["populacao", "População total", "habitantes", "num"],
    ["area_terrestre_km2", "Área terrestre", "km²", "num"],
  ];
  const DESCRICOES = {
    frota_bandeira: "Frota sob bandeira (UNCTAD): total por país e mundo; Brasil também por tipo de navio",
    bandeira_propriedade: "Bandeira de registro × propriedade efetiva (UNCTAD), 2014 em diante",
    poder_naval: "Poder naval (Power at Sea 2.0), 1865 a 2025; tonelagem e número de navios sem submarinos de mísseis balísticos",
    indicadores: "Indicadores do Banco Mundial (WDI), país-ano; gasto militar do SIPRI, sob termos próprios",
    dependencia_fretes: "Participação do transporte nas importações e exportações de serviços comerciais e a diferença entre elas (todos os modais)",
    mahan_cobertura: "As seis condições de Mahan e a cobertura dos dados",
    mahan_indicadores: "Classificação de cada indicador em relação às condições",
  };

  const nf = (o) => new Intl.NumberFormat("pt-BR", o);
  const F = {
    num: nf({ maximumFractionDigits: 1 }),
    int: nf({ maximumFractionDigits: 0 }),
    dec: nf({ maximumFractionDigits: 2 }),
    pct: nf({ maximumFractionDigits: 2 }),
    compacto: nf({ notation: "compact", maximumFractionDigits: 1 }),
  };
  function formatar(v, tipo) {
    if (v === null || v === undefined || Number.isNaN(v)) return "sem dado";
    const s = (F[tipo] || F.num).format(v);
    return tipo === "pct" ? s + "%" : s;
  }
  function formatarEixo(v, tipo) {
    if (tipo === "pct") return F.pct.format(v) + "%";
    return Math.abs(v) >= 1e6 ? F.compacto.format(v) : F.dec.format(v);
  }

  const estado = { dados: {}, meta: null, graficos: {} };
  const $ = (id) => document.getElementById(id);
  const css = (nome) => getComputedStyle(document.documentElement).getPropertyValue(nome).trim();
  const el = (tag, attrs, texto) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    if (texto !== undefined && texto !== null) e.textContent = texto;
    return e;
  };

  /* ---------- filtros ---------- */
  function paisesSelecionados() {
    return PAISES.filter((p) => { const c = $("pais-" + p.iso); return c && c.checked; });
  }
  function intervalo() {
    const ini = parseInt($("ano-ini").value, 10);
    const fim = parseInt($("ano-fim").value, 10);
    return { ini: Number.isFinite(ini) ? ini : -Infinity, fim: Number.isFinite(fim) ? fim : Infinity };
  }
  function noIntervalo(ano) { const r = intervalo(); return ano >= r.ini && ano <= r.fim; }

  /* Anos em que os arquivos publicados trazem a parcela sob bandeira nacional.
     Um ano preenchido não vale para os demais. */
  function coberturaBandeira(linhas) {
    const com = linhas.filter((l) => l.bandeira_detalhada).map((l) => l.ano);
    const estado = com.length === 0 ? "nenhuma" : com.length === linhas.length ? "completa" : "parcial";
    return { estado, anos: com };
  }

  /* Anos sem registro no período da base naval (1865 a 2025), em faixas: "1865–1868, 1945–1953". */
  function faixasSemRegistro(anosComRegistro, ini, fim) {
    const tem = new Set(anosComRegistro);
    const faixas = [];
    for (let a = ini; a <= fim; a++) {
      if (tem.has(a)) continue;
      const u = faixas[faixas.length - 1];
      if (u && u[1] === a - 1) u[1] = a; else faixas.push([a, a]);
    }
    return faixas.map(([i, f]) => (i === f ? String(i) : i + "–" + f)).join(", ");
  }

  /* Título do eixo em linhas curtas nas telas estreitas, para não invadir a legenda. */
  function quebrarRotulo(texto, limite) {
    const linhas = [];
    for (const palavra of texto.split(" ")) {
      const u = linhas.length - 1;
      if (u >= 0 && (linhas[u] + " " + palavra).length <= limite) linhas[u] += " " + palavra;
      else linhas.push(palavra);
    }
    return linhas;
  }

  /* ---------- plugins de gráfico ---------- */
  const pluginMira = {
    id: "mira",
    afterDatasetsDraw(chart) {
      const t = chart.tooltip;
      if (!t || !t.getActiveElements().length) return;
      const x = t.getActiveElements()[0].element.x;
      const { top, bottom } = chart.chartArea;
      const ctx = chart.ctx;
      ctx.save();
      ctx.strokeStyle = css("--texto-2");
      ctx.globalAlpha = 0.5;
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, bottom); ctx.stroke();
      ctx.restore();
    },
  };
  const pluginRotulos = {
    id: "rotulosDiretos",
    afterDatasetsDraw(chart) {
      const visiveis = chart.data.datasets
        .map((d, i) => ({ d, i }))
        .filter(({ i }) => chart.isDatasetVisible(i));
      if (visiveis.length > 4) return;
      const itens = [];
      for (const { d, i } of visiveis) {
        const meta = chart.getDatasetMeta(i);
        for (let k = d.data.length - 1; k >= 0; k--) {
          if (d.data[k] && d.data[k].y !== null && meta.data[k] && !meta.data[k].skip) {
            itens.push({ y: meta.data[k].y, x: meta.data[k].x, texto: d.rotuloCurto || d.label });
            break;
          }
        }
      }
      itens.sort((a, b) => a.y - b.y);
      for (let k = 1; k < itens.length; k++) {
        if (itens[k].y - itens[k - 1].y < 14) itens[k].y = itens[k - 1].y + 14;
      }
      const ctx = chart.ctx;
      ctx.save();
      ctx.fillStyle = css("--texto");
      ctx.font = "12px " + getComputedStyle(document.body).fontFamily;
      ctx.textBaseline = "middle";
      for (const it of itens) ctx.fillText(it.texto, Math.min(it.x + 6, chart.width - 4), it.y);
      ctx.restore();
    },
  };

  /* ---------- gráfico de linhas genérico (um eixo) ---------- */
  function grafico(id, series, opcoes) {
    if (estado.graficos[id]) estado.graficos[id].destroy();
    const canvas = $(id);
    const temDados = series.some((s) => s.data.some((p) => p.y !== null));
    const caixa = canvas.parentElement;
    let aviso = caixa.querySelector(".vazio");
    if (!temDados) {
      canvas.hidden = true;
      if (!aviso) { aviso = el("p", { class: "vazio" }); caixa.appendChild(aviso); }
      aviso.textContent = opcoes.vazio || "Sem dados para os filtros escolhidos.";
      return;
    }
    canvas.hidden = false;
    if (aviso) aviso.remove();
    const texto2 = css("--texto-2");
    const grade = css("--grade");
    const fmt = opcoes.fmt || "num";
    const poucas = series.length <= 4;
    const xs = series.flatMap((s) => s.data.filter((p) => p.y !== null).map((p) => p.x));
    const xMin = opcoes.xMin !== undefined ? opcoes.xMin : Math.min(...xs);
    const xMax = opcoes.xMax !== undefined ? opcoes.xMax : Math.max(...xs);
    // Todas as séries no mesmo domínio de anos (null onde não há dado): o tooltip
    // por índice passa a mostrar um único valor por série para o ano apontado.
    for (const s of series) {
      const m = new Map(s.data.map((p) => [p.x, p.y]));
      s.data = [];
      for (let a = xMin; a <= xMax; a++) s.data.push({ x: a, y: m.has(a) ? m.get(a) : null });
    }
    estado.graficos[id] = new Chart(canvas, {
      type: "line",
      data: {
        datasets: series.map((s) => ({
          label: s.label,
          rotuloCurto: s.curto,
          data: s.data,
          borderColor: css(s.cor),
          backgroundColor: css(s.cor),
          borderWidth: 2,
          borderDash: s.tracejado ? [5, 4] : [],
          pointStyle: s.ponto || "circle",
          pointRadius: 0,
          pointHoverRadius: 5,
          pointHitRadius: 8,
          spanGaps: false,
          tension: 0,
        })),
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        parsing: false,
        normalized: true,
        layout: { padding: { right: poucas ? 112 : 8 } },
        interaction: { mode: "index", intersect: false, axis: "x" },
        scales: {
          x: {
            type: "linear",
            min: xMin, max: xMax,
            ticks: { color: texto2, precision: 0, callback: (v) => String(v) },
            grid: { color: grade },
            title: { display: false },
          },
          y: {
            beginAtZero: opcoes.zero !== false,
            ticks: { color: texto2, callback: (v) => formatarEixo(v, fmt) },
            grid: { color: grade },
            title: { display: true, text: caixa.clientWidth < 520 ? quebrarRotulo(opcoes.rotuloY, 28) : opcoes.rotuloY, color: texto2 },
          },
        },
        plugins: {
          legend: {
            display: series.length >= 2,
            position: "top",
            align: "start",
            labels: { color: css("--texto"), usePointStyle: true, boxWidth: 10, boxHeight: 10 },
          },
          tooltip: {
            backgroundColor: css("--superficie"),
            titleColor: css("--texto"),
            bodyColor: css("--texto"),
            borderColor: css("--borda"),
            borderWidth: 1,
            usePointStyle: true,
            callbacks: {
              title: (itens) => (itens.length ? String(itens[0].parsed.x) : ""),
              label: (c) => " " + c.dataset.label + ": " + formatar(c.parsed.y, fmt),
            },
          },
        },
      },
      plugins: [pluginMira, pluginRotulos],
    });
  }

  /* ---------- tabela acessível ---------- */
  function tabela(destino, colunas, linhas) {
    const caixa = $(destino);
    caixa.replaceChildren();
    if (!linhas.length) { caixa.appendChild(el("p", { class: "vazio" }, "Sem dados para os filtros escolhidos.")); return; }
    const t = el("table");
    const cab = el("thead"); const tr = el("tr");
    colunas.forEach((c) => tr.appendChild(el("th", { scope: "col", class: c.texto ? "texto" : "" }, c.titulo)));
    cab.appendChild(tr); t.appendChild(cab);
    const corpo = el("tbody");
    for (const l of linhas) {
      const r = el("tr");
      colunas.forEach((c, i) => {
        const v = c.valor(l);
        const tag = i === 0 ? "th" : "td";
        const attrs = i === 0 ? { scope: "row" } : {};
        if (c.texto) attrs.class = "texto";
        let txt = v;
        if (!c.texto && i > 0) {
          txt = formatar(v, c.fmt);
          if (v === null || v === undefined) attrs.class = "ausente";
        }
        r.appendChild(el(tag, attrs, txt === null || txt === undefined ? "sem dado" : String(txt)));
      });
      corpo.appendChild(r);
    }
    t.appendChild(corpo);
    caixa.appendChild(t);
  }

  function serieParaTabela(series, fmt) {
    const anos = [...new Set(series.flatMap((s) => s.data.map((p) => p.x)))].sort((a, b) => a - b);
    const mapas = series.map((s) => new Map(s.data.map((p) => [p.x, p.y])));
    const colunas = [{ titulo: "Ano", valor: (l) => l.ano }].concat(
      series.map((s, i) => ({ titulo: s.label, fmt, valor: (l) => (mapas[i].has(l.ano) ? mapas[i].get(l.ano) : null) })));
    return { colunas, linhas: anos.map((ano) => ({ ano })) };
  }

  /* Série contínua por ano: anos sem registro entram como null (lacuna), nunca zero. */
  function serie(linhas, campo, escala) {
    const r = linhas.filter((l) => noIntervalo(l.ano)).sort((a, b) => a.ano - b.ano);
    if (!r.length) return [];
    const porAno = new Map(r.map((l) => [l.ano, l[campo]]));
    const out = [];
    for (let a = r[0].ano; a <= r[r.length - 1].ano; a++) {
      const v = porAno.has(a) ? porAno.get(a) : null;
      out.push({ x: a, y: v === null || v === undefined ? null : v * (escala || 1) });
    }
    return out;
  }

  /* ---------- painel 1: frota ---------- */
  function painelFrota() {
    const medida = $("frota-medida").value;
    const m = MEDIDAS_FROTA[medida];
    const linhas = estado.dados.frota_bandeira || [];
    const series = [];
    for (const p of paisesSelecionados()) {
      if (p.iso === "WLD" && medida === "pct_mundo") continue;
      const r = linhas.filter((l) => l.pais_iso3 === p.iso && l.total_frota);
      if (!r.length) continue;
      series.push({ label: p.nome, curto: p.nome, cor: p.cor, ponto: p.ponto, tracejado: p.tracejado, data: serie(r, medida) });
    }
    grafico("g-frota", series, { rotuloY: m.rotulo, fmt: m.fmt });
    const tab = serieParaTabela(series, m.fmt);
    tabela("t-frota-dados", tab.colunas, tab.linhas);

    const quebras = linhas.filter((l) => l.total_frota && l.nota && /break/i.test(l.nota) && noIntervalo(l.ano)
      && series.some((s) => s.label === (PAISES.find((p) => p.iso === l.pais_iso3) || {}).nome));
    const anosQuebra = [...new Set(quebras.map((l) => l.pais + " " + l.ano))];
    $("n-frota").textContent = "Fonte: UNCTADstat, Merchant fleet by flag of registration and by type of ship (CC BY 3.0 IGO). "
      + "Lacunas indicam ausência de dado, não zero. "
      + (anosQuebra.length
        ? "Quebras de série sinalizadas pela UNCTAD nos totais exibidos: " + anosQuebra.join("; ") + ". Compare os anos antes e depois de cada quebra com cautela. "
        : "Nenhuma quebra de série sinalizada por país pela UNCTAD nos totais exibidos. ")
      + "Em 2011, a fonte primária mudou para todos os países (Lloyd's Register Fairplay até 2010; Clarksons Research desde 2011) e os pesqueiros deixaram de ser contados: "
      + "parte da variação entre 2010 e 2011 pode vir da contagem. Cobre navios mercantes de 100 GT ou mais; valores do início de cada ano.";

    const tipos = linhas.filter((l) => l.pais_iso3 === "BRA" && !l.total_frota);
    const codigos = [...new Set(tipos.map((l) => l.tipo_navio_cod))].sort();
    const st = codigos.map((cod, i) => ({
      label: TIPOS_NAVIO[cod] || (tipos.find((l) => l.tipo_navio_cod === cod) || {}).tipo_navio || cod,
      cor: CORES_TIPOS[i % CORES_TIPOS.length],
      ponto: PAISES[i % 5].ponto,
      data: serie(tipos.filter((l) => l.tipo_navio_cod === cod), medida === "pct_mundo" ? "mil_tpb" : medida),
    }));
    const mt = medida === "pct_mundo" ? MEDIDAS_FROTA.mil_tpb : m;
    grafico("g-frota-tipos", st, { rotuloY: mt.rotulo, fmt: mt.fmt });
    const tt = serieParaTabela(st, mt.fmt);
    tabela("t-frota-tipos-dados", tt.colunas, tt.linhas);
  }

  /* ---------- painel 2: bandeira × propriedade ---------- */
  function painelPropriedade() {
    const iso = $("prop-pais").value;
    const p = PAISES.find((x) => x.iso === iso);
    const r = (estado.dados.bandeira_propriedade || []).filter((l) => l.pais_iso3 === iso);
    const series = [
      { label: "Sob a bandeira " + p.de, curto: "Bandeira", cor: "--s-par-a", ponto: "circle", data: serie(r, "bandeira_mil_tpb") },
      { label: "De propriedade efetiva de empresas " + p.de + " (qualquer bandeira)", curto: "Propriedade", cor: "--s-par-b", ponto: "rect", data: serie(r, "propria_mil_tpb") },
    ];
    grafico("g-propriedade", series, { rotuloY: "mil toneladas de porte bruto (TPB)", fmt: "num" });
    const linhas = r.filter((l) => noIntervalo(l.ano)).sort((a, b) => a.ano - b.ano);
    tabela("t-propriedade-dados", [
      { titulo: "Ano", valor: (l) => l.ano },
      { titulo: "Sob a bandeira (mil TPB)", fmt: "num", valor: (l) => l.bandeira_mil_tpb },
      { titulo: "Propriedade efetiva (mil TPB)", fmt: "num", valor: (l) => l.propria_mil_tpb },
      { titulo: "Própria sob bandeira nacional (mil TPB)", fmt: "num", valor: (l) => l.propria_bandeira_nacional_mil_tpb },
      { titulo: "Própria sob bandeira estrangeira (mil TPB)", fmt: "num", valor: (l) => l.propria_bandeira_estrangeira_mil_tpb },
      { titulo: "Própria sob bandeira desconhecida (mil TPB)", fmt: "num", valor: (l) => l.propria_bandeira_desconhecida_mil_tpb },
      { titulo: "Razão bandeira / propriedade", fmt: "dec", valor: (l) => l.razao_bandeira_propriedade },
      { titulo: "Frota própria sob bandeira estrangeira (%)", fmt: "pct",
        valor: (l) => (l.pct_propria_sob_bandeira_estrangeira === null ? null : l.pct_propria_sob_bandeira_estrangeira * 100) },
    ], linhas);
    const cob = coberturaBandeira(linhas);
    const avisoCobertura = {
      completa: "",
      nenhuma: "Nos anos exibidos, os arquivos publicados não trazem a parcela sob bandeira nacional; ela fica ausente, não é zero. ",
      parcial: "Os arquivos publicados só trazem a parcela sob bandeira nacional em " + cob.anos.join(", ") + "; nos demais anos exibidos ela fica ausente, não é zero. ",
    };
    const TERRITORIO = {
      GBR: "Na frota própria, a bandeira nacional do Reino Unido inclui Ilha de Man, Guernsey e Jersey; a frota por bandeira conta a Ilha de Man em separado e não tem linha para Guernsey nem Jersey. ",
      USA: "Na frota própria, a bandeira nacional dos Estados Unidos inclui Porto Rico e Ilhas Virgens Americanas; a frota por bandeira os conta em separado, com efeito desprezível. ",
    };
    $("n-propriedade").textContent = "Fonte: UNCTADstat, Merchant fleet by flag of registration e Fleet ownership by country of beneficial ownership (CC BY 3.0 IGO). "
      + "As duas linhas medem frotas diferentes: a de bandeira pode incluir navios de donos estrangeiros, e a de propriedade inclui navios sob outras bandeiras. A razão entre elas é indicador indireto, não participação. "
      + "Os cortes de tamanho também diferem: 100 GT ou mais na frota por bandeira e 1.000 GT ou mais na frota por propriedade. "
      + "A porcentagem sob bandeira estrangeira é a parcela estrangeira dividida pelo total; a tonelagem de bandeira desconhecida entra só no total. "
      + "As parcelas vêm da própria tabela de propriedade; não são inferidas como complemento da razão entre as duas frotas. "
      + (TERRITORIO[iso] || "")
      + (linhas.length ? avisoCobertura[cob.estado] : "");
  }

  /* ---------- painel 3: poder naval ---------- */
  function painelNaval() {
    const medida = $("naval-medida").value;
    const m = MEDIDAS_NAVAL[medida];
    const linhas = estado.dados.poder_naval || [];
    const series = [];
    for (const p of paisesSelecionados()) {
      const r = linhas.filter((l) => l.pais_iso3 === p.iso);
      if (!r.length) continue;
      series.push({ label: p.nome, curto: p.nome, cor: p.cor, ponto: p.ponto, data: serie(r, medida, m.escala) });
    }
    $("u-naval").textContent = m.universo || "";
    $("u-naval").hidden = !m.universo;
    grafico("g-naval", series, { rotuloY: m.rotulo, fmt: m.fmt, vazio: "Sem dados navais para os países e anos escolhidos (a base não tem a série Mundo)." });
    const tab = serieParaTabela(series, m.fmt);
    tabela("t-naval-dados", tab.colunas, tab.linhas);
    const semRegistro = paisesSelecionados().filter((p) => series.some((s) => s.label === p.nome)).map((p) => {
      const r = intervalo();
      const faixas = faixasSemRegistro(linhas.filter((l) => l.pais_iso3 === p.iso).map((l) => l.ano),
        Math.max(1865, r.ini), Math.min(2025, r.fim));
      return faixas && p.nome + " " + faixas;
    }).filter(Boolean);
    const cobertura = series.map((s) => {
      const v = s.data.filter((d) => d.y !== null);
      return v.length ? s.label + " " + v[0].x + "–" + v[v.length - 1].x : s.label + ": sem dado";
    });
    $("n-naval").textContent = "Fonte: Crisher & Souva, Power at Sea 2.0, Harvard Dataverse, doi:10.7910/DVN/CW50N0 (CC0 1.0). "
      + "Mede a dimensão material das marinhas de guerra segundo a metodologia dos autores; não mede o Poder Marítimo integral. "
      + (cobertura.length ? "Cobertura com dado no intervalo: " + cobertura.join("; ") + ". " : "")
      + (m.nota ? m.nota + " " : "")
      + (semRegistro.length
        ? "Anos sem registro na base: " + semRegistro.join("; ") + ". Os autores informam que a base não tem dados faltantes e orientam ler ausência como zero nas categorias cobertas; o site mantém a lacuna e não converte para zero."
        : "");
  }

  /* ---------- painel 4: indicadores ---------- */
  function painelIndicadores() {
    const chave = $("ind-medida").value;
    const def = INDICADORES.find((i) => i[0] === chave);
    const base = chave === "indice_dependencia" ? (estado.dados.dependencia_fretes || []) : (estado.dados.indicadores || []);
    const series = [];
    for (const p of paisesSelecionados()) {
      const r = base.filter((l) => l.pais_iso3 === p.iso);
      if (!r.length) continue;
      series.push({ label: p.nome, curto: p.nome, cor: p.cor, ponto: p.ponto, tracejado: p.tracejado, data: serie(r, chave) });
    }
    grafico("g-indicadores", series, { rotuloY: def[2], fmt: def[3], zero: chave !== "indice_dependencia" });
    const tab = serieParaTabela(series, def[3]);
    tabela("t-indicadores-dados", tab.colunas, tab.linhas);
    const info = (estado.dados.mahan_indicadores || []).find((l) => l.nome_indicador === chave);
    let nota = chave.startsWith("gasto_militar")
      ? "Fonte primária: SIPRI Military Expenditure Database (Stockholm International Peace Research Institute, doi:10.55163/CQGC9685), obtida pelo Banco Mundial, World Development Indicators. Uso sujeito aos termos do SIPRI, que exigem licença para uso comercial. "
      : "Fonte: Banco Mundial, World Development Indicators (CC BY 4.0). ";
    if (chave === "indice_dependencia") {
      nota += "Diferença, em pontos percentuais, entre a participação dos serviços de transporte nas importações e nas exportações de serviços comerciais. Inclui todos os modais (marítimo, aéreo, terrestre e outros) e não identifica bandeira nem propriedade dos navios; por isso não é medida de dependência do transporte marítimo estrangeiro. Valor positivo: o transporte pesa mais na cesta de serviços importados do que na de exportados. São fatias de cestas diferentes; servem para comparar trajetórias, não medem déficit em dólares. O nome interno da coluna (indice_dependencia) foi mantido por compatibilidade.";
    } else if (info) {
      nota += "Natureza: " + info.natureza + (info.elemento_mahan ? " da condição " + info.elemento_mahan : "")
        + (info.categoria_complementar ? " (" + info.categoria_complementar + ")" : "") + ". " + info.justificativa + ".";
    }
    $("n-indicadores").textContent = nota + " Lacunas indicam ausência de dado, não zero.";
  }

  /* ---------- painel 5: Mahan ---------- */
  function painelMahan() {
    const nomes = Object.fromEntries(INDICADORES.map((i) => [i[0], i[1] + " (" + i[2] + ")"]));
    tabela("t-mahan-cobertura", [
      { titulo: "Condição", texto: true, valor: (l) => l.elemento },
      { titulo: "Indicador disponível", texto: true, valor: (l) => (l.indicadores ? nomes[l.indicadores] || l.indicadores : "Nenhum indicador quantitativo adequado") },
      { titulo: "Situação", texto: true, valor: (l) => l.situacao },
    ], (estado.dados.mahan_cobertura || []).slice().sort((a, b) => a.ordem - b.ordem));
    tabela("t-mahan-indicadores", [
      { titulo: "Indicador", texto: true, valor: (l) => nomes[l.nome_indicador] || l.nome_indicador },
      { titulo: "Condição de Mahan", texto: true, valor: (l) => l.elemento_mahan || "—" },
      { titulo: "Categoria complementar", texto: true, valor: (l) => l.categoria_complementar || "—" },
      { titulo: "Natureza", texto: true, valor: (l) => l.natureza },
      { titulo: "Justificativa e limites", texto: true, valor: (l) => l.justificativa },
    ], (estado.dados.mahan_indicadores || []).slice().sort((a, b) =>
      (a.elemento_mahan || "z").localeCompare(b.elemento_mahan || "z") || a.nome_indicador.localeCompare(b.nome_indicador)));
  }

  /* ---------- downloads e metadados ---------- */
  function painelDownloads() {
    const meta = estado.meta;
    const caixa = $("t-downloads-lista");
    caixa.replaceChildren();
    const t = el("table");
    const cab = el("tr");
    ["Conjunto", "Linhas", "Arquivos", "SHA-256 do JSON"].forEach((c, i) =>
      cab.appendChild(el("th", { scope: "col", class: i === 0 ? "texto" : "" }, c)));
    const thead = el("thead"); thead.appendChild(cab); t.appendChild(thead);
    const corpo = el("tbody");
    for (const [nome, info] of Object.entries(meta.arquivos)) {
      const r = el("tr");
      r.appendChild(el("th", { scope: "row", class: "texto" }, DESCRICOES[nome] || nome));
      r.appendChild(el("td", {}, F.int.format(info.linhas)));
      const td = el("td");
      td.appendChild(el("a", { href: "dados/" + nome + ".csv", download: "" }, "CSV"));
      td.appendChild(document.createTextNode(" · "));
      td.appendChild(el("a", { href: "dados/" + nome + ".json", download: "" }, "JSON"));
      r.appendChild(td);
      r.appendChild(el("td", {}, info.sha256_json));
      corpo.appendChild(r);
    }
    t.appendChild(corpo);
    caixa.appendChild(t);
  }

  function dataHora(iso) {
    if (!iso) return "não registrada";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return String(iso);
    return d.toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "long", timeStyle: "short" }) + " (horário de Brasília)";
  }

  /* ---------- montagem ---------- */
  function montarControles() {
    const caixa = $("filtro-paises");
    for (const p of PAISES) {
      const rotulo = el("label");
      const c = el("input", { type: "checkbox", id: "pais-" + p.iso });
      c.checked = p.iso !== "WLD";
      const amostra = el("span", { class: "amostra", "aria-hidden": "true" });
      amostra.style.background = "var(" + p.cor + ")";
      rotulo.append(c, amostra, document.createTextNode(p.nome));
      caixa.appendChild(rotulo);
    }
    const sel = $("prop-pais");
    PAISES.filter((p) => p.iso !== "WLD").forEach((p) => sel.appendChild(el("option", { value: p.iso }, p.nome)));
    const ind = $("ind-medida");
    INDICADORES.forEach((i) => ind.appendChild(el("option", { value: i[0] }, i[1] + " (" + i[2] + ")")));
    $("ano-ini").placeholder = "todos";
    $("ano-fim").placeholder = "todos";
    $("filtros-globais").addEventListener("submit", (e) => e.preventDefault());
  }

  /* Data de coleta de cada fonte; vazio em publicações anteriores a esse campo. */
  function coletaPorFonte(coletas) {
    const nomes = { wdi: "Banco Mundial", unctad: "UNCTAD", crisher_souva: "Power at Sea" };
    const partes = Object.keys(nomes).filter((k) => coletas && coletas[k]).map((k) =>
      nomes[k] + " em " + new Date(coletas[k]).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }));
    return partes.length ? " Por fonte: " + partes.join("; ") + "." : "";
  }

  function desenhar() {
    painelFrota(); painelPropriedade(); painelNaval(); painelIndicadores();
  }

  async function carregar(nome) {
    const r = await fetch("dados/" + nome, { cache: "no-cache" });
    if (!r.ok) throw new Error(nome + ": HTTP " + r.status);
    return r.json();
  }

  async function iniciar() {
    montarControles();
    try {
      estado.meta = await carregar("metadados.json");
      const nomes = Object.keys(estado.meta.arquivos);
      const conteudos = await Promise.all(nomes.map((n) => carregar(n + ".json")));
      nomes.forEach((n, i) => { estado.dados[n] = conteudos[i]; });
    } catch (e) {
      $("meta-atualizacao").textContent = "Os dados ainda não foram publicados ou não puderam ser carregados. Tente mais tarde.";
      document.querySelectorAll(".grafico").forEach((g) => g.appendChild(el("p", { class: "vazio" }, "Dados indisponíveis no momento.")));
      return;
    }
    $("meta-atualizacao").textContent = "Dados exportados em " + dataHora(estado.meta.atualizado_em)
      + ". Última coleta bem-sucedida: " + dataHora(estado.meta.ultima_coleta) + "."
      + coletaPorFonte(estado.meta.coleta_por_fonte);
    painelMahan();
    painelDownloads();
    desenhar();
    ["frota-medida", "naval-medida", "ind-medida", "prop-pais", "ano-ini", "ano-fim"].forEach((id) =>
      $(id).addEventListener("change", desenhar));
    $("filtro-paises").addEventListener("change", desenhar);
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", desenhar);
  }

  document.addEventListener("DOMContentLoaded", iniciar);
})();
