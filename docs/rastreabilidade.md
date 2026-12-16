# Matriz de rastreabilidade: PMB-AUDIT-REMEDIATION-01

Correspondência entre os achados das auditorias (GPT e Gemini, dezembro de 2026), as correções, os testes de regressão e as evidências. Testes em `tests/test_coleta.py`; evidências operacionais em `diagnosticos/` e `manifestos/`.

## Política de estados e de saída

Cada fonte termina em SUCESSO, PARCIAL, FALHA ou IGNORADA (fonte desativada, com motivo registrado). A execução termina com código 1 se alguma fonte ativa terminar em FALHA, se uma view obrigatória falhar ou vier vazia, ou se um controle de qualidade encontrar violação. PARCIAL gera aviso; com `falhar_em_parcial: true` no `config.yaml`, também faz a execução falhar.

## Engenharia

| Achado | Problema | Correção | Teste(s) | Evidência |
|---|---|---|---|---|
| ENG-01 | Falso sucesso: código 0 com fontes falhando | Estados por fonte; `codigo_saida()`; resumo no GitHub Actions | `test_eng01_*` (5) | Diagnóstico 16/12: 2 de 4 fontes falharam com job verde (antes) |
| ENG-02 | Falha de view só gerava aviso | Views declaram `requer` e `obrigatoria`; falha ou view vazia bloqueia; view de fonte inativa é IGNORADA | `test_eng02_*` (4) | `v_brasil_navegacao` ausente sem erro (antes) |
| ENG-03 | `WRITE_TRUNCATE` podia apagar anos válidos | Carga em tabela provisória e promoção só se a cobertura não diminuir (`decidir_promocao`) | `test_eng03_*` (5) | — |
| ENG-04 | Objetos sobrescritos entre execuções | Caminhos `<prefixo>/<RUN_ID>/`; upload com `if_generation_match=0` | `test_eng04_*` (2) | — |
| ENG-05 | Brutos do WDI e da ANTAQ não iam ao bucket | Upload do original antes do processamento | `test_eng05_*` | Diagnóstico 16/12: só `tratado/wdi` no bucket (antes) |
| ENG-06 | Anos da ANTAQ com cabeçalho divergente sumiam da tabela consolidada | Uma tabela por ano + view curinga `antaq_<tipo>` | `test_eng06_*` | ANTAQ bloqueada; validação pendente |
| ENG-07 | Manifesto sem proveniência | Campos `run_id`, `git_commit`, `estado`, `uri_bruto`, `tabela`, `linhas`, cobertura, `codificacao`; manifesto público em `manifestos/` | `test_eng07_*` | — |
| ENG-08 | `errors="replace"` silencioso | Detecção de codificação (UTF-8 ou cp1252) registrada no manifesto | `test_eng08_*` (2) | — |
| ENG-09 | Colisão de nomes de coluna | Unicidade global dos nomes finais | `test_eng09_*` | — |
| Gemini | CSV da ANTAQ montado por concatenação | `csv.reader`/`csv.writer` com `;` | `test_gemini_csv_*` | — |
| Gemini | `MODO_LOCAL` apagava arquivos tratados | `limpar()` só fora do modo local | `test_gemini_modo_local_*` | — |
| Gemini | Push na `main` disparava coleta pesada | Coleta só por agendamento e acionamento manual; CI separado (`ci.yml`); views em job leve (`views.yml`) | — (workflows) | — |
| GPT 4.4 | Crisher & Souva: só `.csv` era carregado | Conversão de `.dta`, `.tab`, `.tsv`; versão do conjunto no manifesto | `test_crisher_*` | Diagnóstico 16/12: dois `.dta` baixados e não carregados (antes) |
| GPT 4.1 | Paginação e respostas vazias do WDI | Rejeição de resposta paginada, de erro ou vazia | `test_wdi_*` (3) | Diagnóstico 16/12: 11 indicadores, sem duplicatas |

## Dados e ciência

| Achado | Problema | Correção | Teste(s) | Evidência |
|---|---|---|---|---|
| Gemini (crítico) | Dupla contagem da cabotagem | Medidas `movimentacao` e `transporte` (embarque nos tipos com as duas pontas no Brasil); categorias normalizadas | `test_cabotagem_*` | ANTAQ bloqueada; validação pendente |
| Gemini | Parsing numérico (milhar sem vírgula) | Regra explícita para vírgula decimal e milhar; contagem de pesos inválidos | — | ANTAQ bloqueada |
| Gemini / PMB-DIAG-02 | Sem dimensão de países; totais da UNCTAD | `dim_paises` (ISO, M49, COW); `total_frota` para `shiptype = '0'`; ausência como NULL | `test_unctad_*` | Diagnóstico 16/12 (15:24): categorias e chaves únicas |
| PMB-DIAG-01 | Views só listadas, não validadas | Contagem de linhas de cada view no diagnóstico e na execução | `test_eng02_view_vazia_*` | Diagnóstico 16/12 (15:24): 396, 2.932 e 281 linhas |
| SCI-01 | Seis elementos de Mahan misturados a categorias auxiliares | `elemento_mahan` só para aproximações declaradas; demais como contextuais; `v_mahan_cobertura` com as seis condições | `test_sci01_*` | — |
| SCI-02 | Gasto militar descrito como fração naval | Justificativa corrigida: despesa total, sem parcela naval | `test_sci02_*` | — |
| SCI-03 | Richmond não operacionalizado | **Não implementado nesta sprint**: a operacionalização (M08) será feita com fundamentação textual nas passagens de Mahan e Richmond já examinadas no circuito de revisão; nenhuma categoria improvisada | — | — |
| SCI-04/05 | Comércio e serviços de transporte tratados como marítimos | Reclassificados como contextuais ou indiretos | `test_todos_os_indicadores_*` | — |
| SQL-02 | Hex comparava anos diferentes | Consulta pelo último ano comum a todos os países | — | — |
| SQL-03 | `WLD` como sexta observação | `nacional = FALSE` na `dim_paises` | — | — |
| Novo | Brasil não detalhado como bandeira na tabela de propriedade | `v_bandeira_vs_propriedade` cruza as duas tabelas; NULL quando a bandeira não é detalhada | — | Diagnóstico 16/12 (15:24) |

## Pendências declaradas (não resolvidas nesta sprint)

- **ANTAQ bloqueada**: servidor de download sem resolução de DNS em 16/12/2026. Fonte desativada no `config.yaml` com o motivo; volta quando houver endereço oficial.
- **Views do poder naval**: dependem do esquema das tabelas `naval_*`, que só existirá após a próxima coleta.
- **Richmond (M08)**: operacionalização posterior, fundamentada nas passagens já examinadas de Mahan e Richmond.
- **Escopo incompleto**: com a ANTAQ desativada, uma execução verde valida só as três fontes ativas, não o escopo original de quatro. O resumo de cada execução informa essa completude.
- **Licenças específicas (M09)**: termos da ANTAQ e da coleção Crisher & Souva a confirmar.
- **Custo das consultas**: a conta de serviço não lista jobs; não ampliamos a permissão só para isso (PMB-DIAG-03).

## Critérios de aceite do PR

| Critério | Situação |
|---|---|
| Falhas parciais não produzem falso sucesso | Implementado e testado |
| Coletas incompletas não substituem bases válidas | Implementado e testado |
| Arquivos originais preservados | Implementado e testado (WDI); demais fontes já enviavam |
| Stata processado e testado | Implementado e testado |
| Manifestos vinculados às execuções | Implementado e testado |
| Views da UNCTAD sobre os esquemas reais | Implementadas; validação na próxima coleta |
| Bloqueio da ANTAQ registrado | Registrado no `config.yaml` e neste documento |
| Testes de regressão executados em nuvem | Workflow `ci.yml` (resultado no PR) |
| Matriz de rastreabilidade | Este documento |
| Nenhum merge automático | Merge pelo autor, após revisão |
