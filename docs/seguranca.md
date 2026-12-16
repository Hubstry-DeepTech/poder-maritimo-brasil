# Segurança: PMB-SECURITY-HARDENING-01

Matriz de riscos, controles, testes e riscos residuais do pipeline. Cobre injeção de SQL (SQL Injection), injeção de comando (Command Injection) e abuso de permissões.

## S01. Inventário das superfícies

O Bandit (analisador estático de segurança para Python) apontou 31 ocorrências na versão anterior: 30 do tipo B608 ("possível injeção de SQL por construção de string") e uma B108 (diretório temporário fixo). Classificação de cada superfície:

| Superfície | Origem dos dados interpolados | Classificação antes | Controle aplicado |
|---|---|---|---|
| `coleta.yml`: `python executar.py ${{ github.event.inputs.fontes }}` | Entrada do usuário no acionamento manual | **Vulnerável** (injeção de comando; exploração exige escrita no repositório) | Entrada por variável de ambiente, validação por allowlist no shell e no Python |
| `executar.py`: argumentos de linha de comando | Workflow ou terminal | Dependente de validação | `validar_argumentos()`: só fontes conhecidas e `--so-views`; saída 2 no resto |
| `config.yaml`: projeto, dataset, região, bucket, chaves | Arquivo versionado, revisado por PR | Dependente de validação | `validar_cfg()` no carregamento |
| `sql/*.sql`: substituição de `${projeto}` e `${dataset}` | Arquivos versionados e valores do config validado | Segura (com o config validado) | — |
| `comum.py`: consultas de cobertura, duplicatas e chaves perdidas | Nomes de tabela e coluna do código e do config | Dependente de validação | `ident()` e `projeto()` em todos os identificadores |
| `crisher_souva.py`: nome da tabela a partir do nome do arquivo do Dataverse | **Fonte externa** | Segura: reduzido a `[a-z0-9_]` antes do uso | `ident()` na promoção |
| Cabeçalhos de CSV que viram colunas | Fontes externas | Segura: normalizados por `nome_coluna()` | `ident()` nas chaves |
| `diagnostico.py`: consultas de leitura | Config e nomes devolvidos pelo `INFORMATION_SCHEMA` | Dependente de validação | `validar_cfg()` e `ident()` em nomes vindos do BigQuery |
| `validar_sql.py`: tabelas temporárias | Nomes extraídos dos `sql/*.sql` | Dependente de validação | `ident()` |
| `comum.py`: `TMP` em `/tmp` | Ambiente | Baixo risco | `tempfile.gettempdir()` |

Nenhum valor vindo de fora (país, ano, texto) é interpolado em SQL hoje: não há interface de consulta interativa. Quando houver (por exemplo, um App da Hex com filtros), os valores devem entrar como parâmetros nativos do BigQuery, com `seguro.config_consulta([...])`. O teste `test_s02_parametros_nativos_para_valores` documenta o padrão.

Identificadores (projeto, dataset, tabela, coluna) não podem ser parametrizados no BigQuery. Por isso passam pela allowlist de `coleta/seguro.py`, que aceita só `[A-Za-z_][A-Za-z0-9_]{0,127}` (e o padrão de IDs de projeto). As 30 linhas B608 restantes estão marcadas com `# nosec B608`: todas interpolam apenas identificadores validados por `seguro.py` e nenhum valor externo. O Bandit roda no CI e falha em severidade média ou alta.

## Controles implementados

| Item | Controle | Teste(s) |
|---|---|---|
| S02 | Allowlist de identificadores (`ident`, `projeto`, `regiao`, `tabela_fq`) | `test_s02_identificador_*` (10), `test_s02_identificadores_legitimos_passam` |
| S02 | Validação do config no carregamento | `test_s02_config_malicioso_*`, `test_s02_chave_de_promocao_*` |
| S02 | Teto de 5 GB faturáveis por consulta (`maximum_bytes_billed`), em todo o pipeline e no diagnóstico | `test_s02_consultas_tem_teto_*`, `test_s02_diagnostico_*` |
| S02 | Padrão de parâmetros nativos para valores | `test_s02_parametros_nativos_*` |
| S03 | Entrada do workflow por variável de ambiente e allowlist; nenhuma interpolação de entrada em `run:` | `test_s03_coleta_valida_*`, `test_s03_workflows_*` e checagem no CI |
| S03 | Argumentos validados antes de carregar config ou acessar a nuvem | `test_s03_argumentos_*` (5) |
| S03 | Publicação automática (git push) só na `main` | `test_s03_workflows_*` |
| S04 | Bandit no CI; CodeQL pela configuração padrão do GitHub (*default setup*), já ativa no repositório; Dependabot (pip e actions) | `test_s04_*` |
| S06 | `infra/menor_privilegio.sh`: verificação somente leitura por padrão; criação da conta exclusiva do CI só com `APLICAR=1`; nada é removido | `test_s06_*` |

## S06. Google Cloud: estado e comandos para o administrador

Estado atual, configurado pelo `infra/configurar_gcp.sh`:

- **Conta da coleta** (`poder-maritimo-coleta`): `storage.objectAdmin` só no bucket do projeto; `bigquery.jobUser` no projeto; WRITER só no dataset `poder_maritimo`.
- **CI**: usa a mesma conta da coleta (risco residual R10).
- **Hex** (`hex-leitor`): READER no dataset.
- **Federação de identidade**: o provedor aceita só tokens do dono `Hubstry-DeepTech`, e só este repositório pode assumir a conta. *Forks* não recebem o token.

Comandos, no Cloud Shell:

```
bash infra/menor_privilegio.sh              # só verifica: papéis, acesso ao dataset, federação, logs de auditoria
APLICAR=1 bash infra/menor_privilegio.sh    # cria a conta exclusiva do CI, só leitura (decisão do administrador)
```

Depois do `APLICAR=1`, um PR à parte troca a conta do job `views-sobre-dados-reais` no `ci.yml`.

Nota sobre o CodeQL: a primeira versão deste PR trazia um workflow avançado (`codeql.yml`). O GitHub o rejeitou porque a configuração padrão já estava habilitada, e as duas não podem coexistir. A análise não reportou nenhum achado. O workflow foi removido; a configuração padrão cobre Python e GitHub Actions. Os resultados aparecem na aba Security do repositório.

## Riscos residuais

| Risco | Situação | Mitigação |
|---|---|---|
| CI com a credencial da coleta, que escreve no dataset (R10) | Aberto até o administrador rodar `APLICAR=1` | Script pronto; o job do CI só cria tabelas temporárias de sessão |
| Conta da coleta assumível de qualquer branch deste repositório | Aberto | Só quem tem escrita cria branches; a restrição por branch exige mudar o mapeamento do provedor (mudança sensível, não incluída) |
| `sql/*.sql` executados como estão | Aceito | Arquivos versionados; toda mudança passa por PR e pela validação em tabelas temporárias |
| Logs de auditoria de acesso a dados | A verificar | A seção 5 do script mostra a configuração atual do projeto |
| Interface interativa futura (Hex com filtros) | Não existe hoje | Usar parâmetros nativos (`seguro.config_consulta`) e nunca concatenar valores |
