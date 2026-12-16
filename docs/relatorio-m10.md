# Relatório M10: coleta qualificada (16/12/2026)

Execução `49838291190-1` do workflow de coleta, acionada manualmente após o merge do PR PMB-AUDIT-REMEDIATION-01. Resultado: **sucesso das três fontes ativas**; escopo original incompleto (ANTAQ desativada). Evidências: [`manifestos/49838291190-1.jsonl`](../manifestos/49838291190-1.jsonl) e [`diagnosticos/2026-12-16-1602.md`](../diagnosticos/2026-12-16-1602.md).

## 1. Diagnóstico operacional

| Fonte | Estado | Arquivos | Linhas carregadas | Cobertura |
|---|---|---|---|---|
| Banco Mundial (WDI) | SUCESSO | 11 de 11 | 3.328 | 1960-2025 (varia por indicador; conectividade só 2006-2021) |
| UNCTAD | SUCESSO | 2 de 2 | 64.670 (bandeira) e 75.404 (propriedade) | 1980-2026 e 2014-2026 |
| Crisher & Souva | SUCESSO | 2 de 2 | 5.933 (painel) e 161 (dados do modelo) | 1865-2025 |
| ANTAQ | IGNORADA | — | — | Bloqueada: servidor sem resolução de DNS |

Completude do escopo original: 3 de 4 fontes. A execução verde não valida o escopo completo.

Volume no bucket: cerca de 9 MB em pastas imutáveis por execução (`bruto/`, `tratado/`, `manifestos/`). Os JSON originais do Banco Mundial agora estão preservados (11 objetos em `bruto/wdi/`), o que não acontecia na primeira coleta.

## 2. Primeiro manifesto público sanitizado

[`manifestos/49838291190-1.jsonl`](../manifestos/49838291190-1.jsonl): 31 registros (15 arquivos baixados e 16 eventos de estado). Correção: a primeira versão deste relatório dizia 32. Cada arquivo baixado tem endereço de origem, SHA-256, tamanho, linhas, cobertura, codificação detectada, caminho do bruto no bucket, identificador da execução (com tentativa) e SHA completo do commit. Os eventos registram o estado de cada fonte, view e controle. Nenhum endereço contém credencial: as fontes são públicas e o Dataverse é acessado sem chave. O manifesto anterior, do job de views, está em `manifestos/49837880565-1.jsonl`.

## 3. Esquema e cobertura da base naval (exploratória)

**Tabela principal: `naval_poweratsea_v2_data_1865_2025`.** São 32 colunas, entre elas `cowcode`, `country`, `year`, tonelagens (`base_ton`, `grandtotal_ton` e outras), contagens por classe de navio (porta-aviões, encouraçados, submarinos) e `navy_strength`. Tem 5.933 linhas e 80 países, de 1865 a 2025. A chave (`cowcode`, `year`) é única: zero duplicatas.

| País | Código COW | Linhas | Período |
|---|---|---|---|
| Brasil | 140 | 161 | 1865-2025 (completo) |
| Estados Unidos | 2 | 161 | 1865-2025 (completo) |
| Reino Unido | 200 | 161 | 1865-2025 (completo) |
| Japão | 740 | 157 | 1865-2025 (4 anos ausentes) |
| China | 710 | 148 | 1869-2025 (9 anos ausentes) |

Achados de qualificação:

- **Código de país em formato decimal.** O Stata gravou o `cowcode` como decimal ("140.0"). A view naval vai converter por `FLOAT64` antes de `INT64`. A conversão direta devolve nulo, como o diagnóstico mostrou.
- **Campos com ausências relevantes.** `amp_ton` está vazio em 4.002 linhas, `battleships` em 1.895 e `country` (o nome) em 1.783. O `cowcode` nunca falta. Os vazios são NULL, não zero.
- **Tabela auxiliar.** A `naval_poweratsea_surmodel_data` é formato largo e traz dados preparados para um modelo dos autores (logaritmos, estimativas, `esample`). Ela não serve como série primária. Sugestão: manter só como referência, fora das views analíticas.
- **Chave proposta para a proteção de promoção:** `naval_poweratsea_v2_data_1865_2025: [cowcode, year]`. Aguarda aceite antes de entrar no `config.yaml`.

## 4. Evidências dos controles de promoção

- As tabelas `wdi`, `unctad_merchantfleet` e `unctad_fleetbeneficialowners` já existiam. Foram recarregadas e promovidas, com a hora de modificação da M10. As fontes terminaram em SUCESSO, e não em PARCIAL. Pelo código, isso significa que a comparação de chaves (`EXCEPT DISTINCT`) não encontrou nenhuma combinação perdida, e que a carga nova não tinha duplicatas.
- As tabelas `naval_*` eram novas e foram promovidas pela regra "tabela nova", depois do controle de linhas.
- Não restou nenhuma tabela provisória `_staging_*` no dataset: a limpeza funcionou.
- **Limitação.** O motivo de cada promoção ("cobertura mantida", "tabela nova") hoje fica só no log do Actions, e não no manifesto. A evidência pública é indireta. Ajuste proposto: gravar a decisão e o motivo no manifesto.

## 5. Views e controles de qualidade

| View | Linhas |
|---|---|
| `dim_paises` | 6 |
| `v_painel_paises` | 396 |
| `v_elementos_mahan` | 3.328 |
| `v_mahan_cobertura` | 6 |
| `v_dependencia_fretes` | 281 |
| `v_frota_bandeira` | 1.686 |
| `v_bandeira_vs_propriedade` | 65 |
| `v_brasil_navegacao` | IGNORADA (ANTAQ inativa) |

Os três controles de unicidade de chave (WDI e as duas tabelas da UNCTAD) deram 0 violações. O controle das participações da cabotagem foi ignorado, porque a ANTAQ está inativa.

## 6. Pendências remanescentes

| Pendência | Natureza | Proposta |
|---|---|---|
| ANTAQ bloqueada | Fonte | Monitorar o servidor; procurar um endereço oficial alternativo |
| View do poder naval (`v_poder_naval`) | Engenharia | Escrever com conversão do `cowcode` e junção com `dim_paises`; validar no CI |
| Chave de promoção da base naval | Engenharia | `[cowcode, year]`, aguardando aceite |
| Motivo da promoção no manifesto | Engenharia | Gravar decisão e motivo por tabela |
| Diagnóstico não disparou depois da coleta manual | Engenharia | Rodar o diagnóstico como último passo da coleta, em vez de depender do gatilho `workflow_run` |
| R10: conta exclusiva do CI | Segurança | Recomendação; depende de um comando do administrador |
| M08: Richmond | Ciência | Operacionalização fundamentada nas passagens já examinadas |
| M09: licenças específicas | Jurídico | Confirmar os termos da ANTAQ e da coleção Crisher & Souva |
| Rupturas de série (24 notas "Break" da UNCTAD) | Ciência | Tratar nas análises longitudinais |
| Ausências na base naval | Ciência | Qualificar antes de comparar classes de navio |

As quatro pendências de engenharia são pequenas. Cabem num único PR curto, sem sprint arquitetural nova.
