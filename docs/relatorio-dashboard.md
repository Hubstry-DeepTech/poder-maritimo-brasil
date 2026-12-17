# Relatório técnico: PMB-DASHBOARD-01 (site científico)

Este relatório descreve a implementação do site estático do projeto, conforme a deliberação PMB-DASHBOARD-01 (itens M01 a M07). O site apresenta os dados já validados em painéis interativos, uma página de metodologia e arquivos para download. Ele não substitui a Hex (plataforma de notebooks de dados), que continua disponível para consultas de somente leitura.

## 1. Arquitetura (M01)

```
views do BigQuery ──► coleta/exportar_site.py ──► site/dados/*.json|csv + metadados.json
                                                          │
                              site/ (HTML, CSS, JS, Chart.js local) ──► GitHub Pages
```

- **Hospedagem.** GitHub Pages, no mesmo repositório, publicado por GitHub Actions. Não há repositório novo, servidor, banco de dados nem autenticação.
- **Domínio previsto.** `poder-maritimo.hubstry.dev`. A configuração de DNS depende de autorização (seção 7).
- **Frontend.** HTML, CSS e JavaScript sem etapa de compilação. A biblioteca de gráficos Chart.js 4.6.3 (licença MIT) está copiada em `site/vendor/`; nada é carregado de CDN (Content Delivery Network, rede de distribuição de conteúdo).
- **Segurança do frontend.** Cada página declara uma política de segurança de conteúdo (Content Security Policy, CSP) que só aceita recursos do próprio site. Não há script nem estilo embutido no HTML. Todo texto vindo dos dados entra na página como texto, nunca como HTML.
- **Notebook do usuário.** Nenhuma etapa roda localmente; exportação e publicação rodam no GitHub Actions.

## 2. Painéis (M02)

| Painel | Conteúdo | Fonte |
|---|---|---|
| 1. Frota sob bandeira | Total por país (participação mundial, porte bruto, arqueação ou número de navios) e frota brasileira por tipo de navio | UNCTAD |
| 2. Bandeira × propriedade | Frota sob a bandeira do país e frota de propriedade efetiva de empresas do país, de 2014 em diante | UNCTAD |
| 3. Poder naval | Participação na tonelagem mundial, tonelagem, navios e categorias, de 1865 a 2025 | Power at Sea 2.0 |
| 4. Indicadores | Doze séries do Banco Mundial e a diferença entre transporte nas importações e nas exportações de serviços | Banco Mundial |
| 5. Condições de Mahan | Quadro de cobertura das seis condições e classificação de cada indicador | Views do projeto |

Decisões que atendem às restrições da deliberação:

- **Sem índice sintético.** Nenhum indicador é somado ou ponderado. O painel 5 é um quadro de cobertura, não uma medição.
- **Medidas separadas.** Número de navios, porte bruto (TPB), arqueação bruta (GT), registro, propriedade e movimentação aparecem como medidas distintas, com unidade no eixo.
- **Capacidade naval não é Poder Marítimo.** O painel 3 diz isso no subtítulo e na nota de fonte.
- **Ausência não é zero.** Anos sem dado viram lacuna no gráfico e "sem dado" na tabela.
- **Filtros.** Países e intervalo de anos valem para os painéis comparativos; cada painel tem seu seletor de medida.

### Regras de visualização aplicadas

- Um eixo vertical por gráfico (nenhum eixo duplo).
- Cor fixa por país, independente dos filtros. Cada país também tem um marcador próprio, para não depender só da cor.
- Legenda para duas ou mais séries e rótulo direto no fim das linhas quando há até quatro.
- Linha vertical e caixa de valores ao passar o cursor (um valor por série para o ano apontado).
- Tabela com os dados de cada gráfico, para leitores de tela e para conferência.
- Modo escuro com tons próprios, não inversão automática.

Paletas verificadas com o validador da skill de visualização (contraste, separação para daltonismo e distinção em visão normal):

| Paleta | Modo | Resultado |
|---|---|---|
| Países (5 cores) | claro | Sem reprovação. Aviso de contraste abaixo de 3:1 em quatro cores, atendido com rótulos diretos e tabela de dados |
| Países (5 cores) | escuro | Todas as verificações aprovadas |
| Bandeira × propriedade (2 cores) | claro e escuro | Todas as verificações aprovadas |

## 3. Metodologia (M03)

A página `metodologia.html` traz objetivos, fundamentação preliminar em Mahan e Richmond, fontes, dicionário de dados e unidades, cobertura (calculada dos próprios arquivos publicados), tratamento, limitações, lacunas, quebras de série, situação da ANTAQ (Agência Nacional de Transportes Aquaviários), proveniência, data da última atualização e licenças. Ela declara que as hipóteses causais seguem em investigação e não apresenta conclusões definitivas.

## 4. Exportação e publicação (M04)

`coleta/exportar_site.py`:

1. consulta apenas as views analíticas (`v_*`), com identificadores validados e teto de 5 GB faturáveis por consulta;
2. grava JSON e CSV num diretório temporário;
3. valida número mínimo de linhas, colunas esperadas e unicidade da chave país-ano;
4. compara o hash do conteúdo com o da publicação anterior e só substitui `site/dados/` se houver mudança;
5. grava `metadados.json` com data, execução, commit, hashes SHA-256, fontes e licenças.

Se a validação falhar, o script sai com erro antes de copiar qualquer arquivo, e nada é gravado nem publicado. A cópia para `site/dados/` é sequencial, não atômica (R03). A integridade da publicação vem da ordem do workflow: o commit de `site/dados/` e a implantação no Pages só rodam se todas as etapas anteriores (exportação, validação de hashes e testes) terminarem com sucesso. Uma cópia interrompida faz o job falhar sem commit.

`.github/workflows/site.yml`:

| Gatilho | Exporta | Grava `site/dados/` | Publica no Pages |
|---|---|---|---|
| Push na `main` (mudança no site ou no exportador) | sim | na `main` | sim |
| Chamada pela coleta, depois de coleta bem-sucedida na `main` | sim | na `main` | sim |
| Acionamento manual na `main` | sim | na `main` | sim |
| Qualquer branch | não (job ignorado, sem autenticação) | não | não |

A coleta (`coleta.yml`) ganhou um job final `site` que só roda se a coleta terminar com sucesso. Não há nova coleta integral nesta tarefa.

**Controle S03 mantido (R01).** Nas primeiras execuções de revisão, a branch `site/pmb-dashboard-01` exportou os dados com a credencial de coleta e os gravou na própria branch. A auditoria do PR #13 apontou que essa conta tem escrita no dataset e no bucket, o que excede o necessário para um site estático. Correção: o workflow do site não dispara mais em branches, e os jobs de exportação e publicação exigem `refs/heads/main`. As branches usam os dados já versionados em `site/dados/`, validados offline pelo CI. O teste S03 voltou à forma estrita (todo `git push` de workflow só na `main`), e um teste novo garante que nenhum job do site autentica fora da `main`. Nenhuma permissão do IAM foi alterada.

Observação fora do escopo do site: o job `views-sobre-dados-reais` do `ci.yml`, aprovado em auditorias anteriores, também autentica em branches com a mesma conta. A conta de CI só de leitura (R10, script `infra/menor_privilegio.sh`, pronto e não aplicado) resolveria os dois casos e depende de autorização.

### Evidência de execução real

Execução 50146573948 (branch `site/pmb-dashboard-01`, commit be2d579): testes aprovados, exportação concluída e dados gravados no commit ed1c327.

| Conjunto | Linhas |
|---|---|
| frota_bandeira | 512 |
| bandeira_propriedade | 65 |
| poder_naval | 788 |
| indicadores | 396 |
| dependencia_fretes | 281 |
| mahan_cobertura | 6 |
| mahan_indicadores | 11 |

As contagens de `bandeira_propriedade`, `poder_naval`, `indicadores` e `dependencia_fretes` coincidem com as das views no relatório M10.

## 5. Licenças e titularidade (M05)

As licenças foram conferidas nas próprias fontes em 17/12/2026, além dos manifestos:

| Fonte | Licença | Evidência na fonte original |
|---|---|---|
| UNCTADstat | CC BY 3.0 IGO | Página About do UNCTADstat (unctadstat.unctad.org/EN/About.html): todo o material do site está sob Creative Commons Attribution 3.0 IGO |
| Banco Mundial, WDI | CC BY 4.0 | Catálogo de dados do WDI (datacatalog.worldbank.org, dataset 0037712) indica CC BY 4.0; os termos de uso de datasets aplicam CC BY 4.0 salvo indicação em contrário e avisam que indicadores de terceiros podem ter termos adicionais |
| Power at Sea 2.0 (Harvard Dataverse) | CC0 1.0 | Campo `license` do registro da versão específica do DOI (`latestVersion` de doi:10.7910/DVN/CW50N0), lido pela API pública pelo workflow `licencas.yml`, com termos de uso, termos de acesso e arquivos restritos (seção 5.1). O mesmo campo é gravado no manifesto de cada coleta |

### 5.1 Licença específica do Power at Sea 2.0 (R04)

A licença-padrão de uma instalação do Dataverse não prova, sozinha, a licença de um dataset. Por isso o workflow `licencas.yml` lê o registro público da versão específica do dataset e publica, como anotações da execução, a versão, a data de publicação, a licença com URI, os termos de uso e de acesso e o número de arquivos restritos. O workflow falha se a licença não for CC0 1.0. Resultado: ver seção 10.

Limite: o campo `license` é a licença formalmente atribuída à versão do dataset. Se o depositante não escolheu outra, o Dataverse atribui CC0 1.0 por padrão. Juridicamente, é a licença que vale para a versão publicada; a confirmação visual na página do dataset continua recomendada e fica registrada como pendência menor.

- A titularidade foi preservada: autor responsável Guilherme Gonçalves Machado; infraestrutura Hubstry Deep Tech; assistência computacional de inteligência artificial (IA).
- O site e o README não mencionam nenhuma instituição parceira, patrocinadora ou responsável. Um teste automático impede essa menção sem autorização.
- Nenhum dado pessoal é publicado. Um teste procura padrões de CPF (Cadastro de Pessoas Físicas) nos textos públicos.

## 6. Verificações (M06)

| Verificação | Como |
|---|---|
| Integridade dos dados | `exportar_site.py --validar` confere o SHA-256 de cada JSON com `metadados.json`; teste confere linhas e hash dos CSV |
| Gráficos correspondem aos dados | Gráficos e tabelas são gerados da mesma série; capturas em `docs/evidencias/site/` |
| Sem credenciais | Teste procura chaves privadas, tokens e e-mails de conta de serviço em `site/`; o frontend só faz requisições ao próprio site |
| Filtros e downloads | Captura com filtro de ano e país aplicados; links de download apontam para arquivos existentes |
| Responsividade | Capturas em 1280 px e 390 px de largura |
| Acessibilidade | Link para pular ao conteúdo, foco visível, `lang="pt-BR"`, tabelas com cabeçalhos, marcadores além da cor, modo escuro |
| Links | Teste confere que todo link local aponta para arquivo existente |
| Valores ausentes | Teste confere nulo no JSON e vazio no CSV; lacunas visíveis nos gráficos |
| Console do navegador | Sem erros nas capturas (Chrome sem interface) |
| Controles anteriores | Os 94 testes anteriores seguem aprovados; total atual: 111 |

Capturas (geradas por `docs/evidencias/site/capturar.py` com os dados reais exportados):

- `01-pagina-inicial-claro.jpg`, `02-pagina-inicial-escuro.jpg`, `03-celular.jpg`
- `10-painel-frota.jpg` a `15-downloads.jpg`, incluindo a caixa de valores do painel naval e o painel de indicadores filtrado
- `20-metodologia.jpg`

## 7. Publicação e DNS (M07): passos que dependem de autorização

Nada abaixo foi feito. São ações do responsável pelo repositório e pelo domínio.

1. **Ativar o Pages.** No repositório, Settings → Pages → Build and deployment → Source: **GitHub Actions**.
2. **Merge do PR.** O push na `main` dispara `site.yml`, que exporta, grava `site/dados/` e publica. O endereço provisório será `https://hubstry-deeptech.github.io/poder-maritimo-brasil/`.
3. **DNS na Cloudflare** (zona `hubstry.dev`): registro `CNAME`, nome `poder-maritimo`, destino `hubstry-deeptech.github.io`, proxy desligado (nuvem cinza, "DNS only") para o GitHub emitir o certificado.
4. **Domínio no GitHub.** Settings → Pages → Custom domain: `poder-maritimo.hubstry.dev`; depois de verificado, marcar **Enforce HTTPS**.
5. **Recomendado.** Verificar o domínio `hubstry.dev` nas configurações de Pages da organização no GitHub, o que impede que outra conta use subdomínios dele.

Se o passo 1 não for feito antes do merge, só o job de publicação falha; a exportação e os dados na `main` ficam corretos, e basta reexecutar o workflow depois.

## 8. Custo e cotas

| Item | Estimativa |
|---|---|
| GitHub Pages | Gratuito para repositório público. Limites: site de até 1 GB (o site tem cerca de 1,1 MB) e banda de 100 GB por mês (limite flexível) |
| GitHub Actions | Gratuito em repositório público |
| BigQuery | Sete consultas às views por exportação, sobre um dataset de dezenas de MB; muito abaixo da cota gratuita de 1 TiB por mês. Teto de 5 GB por consulta |
| Serviços pagos | Nenhum contratado; nenhum faturamento adicional habilitado |

Custo incremental estimado: zero.

## 9. Pendências

- Confirmação visual da licença na página do dataset no Harvard Dataverse (recomendada; a licença da versão já está verificada pela API).
- Conta de CI só de leitura (R10), depende de autorização.
- Ativar o Pages, configurar o DNS e o domínio (seção 7), com autorização.
- ANTAQ segue bloqueada; o painel de cabotagem depende dela.
- Categorias de Richmond: etapa posterior, fora desta tarefa.
- Hash dos arquivos tratados no bucket continua sem registro (pendência anterior).
- Exercícios científicos: fora desta tarefa, por decisão da deliberação.

## 10. Correções da auditoria do PR #13

| Achado | Correção |
|---|---|
| R01: exportação autenticada em branches com conta de escrita | `site.yml` só dispara na `main`; jobs `exportar` e `publicar` exigem `refs/heads/main`; teste S03 estrito restaurado; teste novo `test_r01_exportacao_autenticada_so_na_main`. IAM inalterado |
| R02: `indice_dependencia` apresentado como dependência | Rótulo, nota, metodologia e README descrevem a medida como diferença entre participações dos serviços de transporte, de todos os modais; nome interno mantido por compatibilidade; teste novo impede o termo "dependência marítima" |
| R03: atomicidade não demonstrada | Documentação corrigida: validação prévia, cópia local sequencial e publicação por commit e Pages condicionada ao sucesso das etapas anteriores |
| R04: licença específica do dataset | Workflow `licencas.yml` com leitura do registro da versão do DOI (seção 5.1) |

Identidade visual: logotipo da Hubstry no rodapé (versão clara e escura), ícone como favicon e no cabeçalho, e selo do NVIDIA Inception Program no rodapé, com a frase "A Hubstry Deep Tech, responsável pela infraestrutura, participa do programa NVIDIA Inception". O selo é o arquivo oficial para tela, sem alteração, sobre fundo branco também no modo escuro.

### Resultado da verificação R04 (execução 50149738864, commit 4aff1df)

| Campo do registro da versão | Valor |
|---|---|
| Versão | 2.0 (RELEASED), publicada em 28/05/2026 |
| Licença | CC0 1.0 (http://creativecommons.org/publicdomain/zero/1.0) |
| Termos de uso adicionais | nenhum |
| Termos de acesso | nenhum |
| Arquivos restritos | 0 |

Execuções sobre o commit 4aff1df: CI, CodeQL e o workflow de licenças aprovados. O workflow do site não foi disparado na branch, como exige o R01.
