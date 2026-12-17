# Poder Marítimo Brasileiro: análise comparada de dados públicos

Infraestrutura de pesquisa auditável sobre o poder marítimo brasileiro. O projeto foi estruturado para reunir séries sobre marinha mercante, cabotagem, portos e poder naval, comparando o Brasil com Reino Unido, Estados Unidos, Japão e China. O foco analítico é examinar a hipótese de que o Brasil depende de frotas estrangeiras na navegação de longo curso e de que a cabotagem tem peso limitado no seu transporte aquaviário de cargas. A análise também examina a aplicabilidade contemporânea das categorias clássicas do poder marítimo em diferentes contextos nacionais.

O projeto adota como referências teóricas os estudos clássicos sobre poder marítimo de Alfred Thayer Mahan (1840-1914) e de Herbert Richmond (1871-1946). O mapeamento entre conceitos e indicadores está em [docs/hipotese.md](docs/hipotese.md). As fontes e seus termos de uso estão em [docs/fontes.md](docs/fontes.md).

## Escopo

- **Marinha mercante:** frota por bandeira de registro e por país do proprietário efetivo.
- **Cabotagem e longo curso:** carga brasileira por tipo de navegação, desde 2010.
- **Portos:** atracações e tempos de espera, operação e estadia nos portos brasileiros.
- **Comércio e transporte:** indicadores de comércio exterior e de participação dos serviços de transporte nas transações internacionais de cada país.
- **Poder naval:** tonelagem das frotas militares, como indicador parcial da capacidade naval, na cobertura temporal da base utilizada.

## Países comparados

A seleção dos países é intencional, não estatisticamente representativa.

- **Reino Unido:** referência histórica central nas obras de Mahan e de Richmond.
- **Estados Unidos:** caso de consolidação do poder marítimo moderno, naval e comercial, desde o fim do século XIX.
- **Japão:** potência marítima industrial asiática do século XX.
- **China:** caso contemporâneo de expansão das capacidades navais e mercantes.

O agregado mundial serve de referência e não conta como observação nacional. Essa seleção permite comparação exploratória, mas não demonstra, por si só, a universalidade de nenhuma teoria. A lista fica em `config.yaml`.

## Arquitetura

```
fontes públicas ──► GitHub Actions ──► Google Cloud Storage (bruto, tratado, manifestos)
                                                │
                                                ▼
                         BigQuery: tabelas brutas ──► views analíticas ──► Hex
                                                              │
                                                              ▼
                                      agregados JSON/CSV ──► site estático (GitHub Pages)
```

- O **GitHub Actions** executa a coleta mensalmente e sob demanda. A autenticação no Google Cloud usa federação de identidade (Workload Identity Federation), sem chave armazenada no repositório.
- O **Google Cloud Storage (GCS)** foi configurado para armazenar, num *bucket* privado na região de São Paulo, os arquivos originais preservados pelos coletores, os arquivos tratados e os manifestos de execução. *Bucket* é o contêiner de armazenamento do serviço.
- O **BigQuery** carrega as tabelas a partir do GCS, no dataset `poder_maritimo`. Sobre elas ficam as *views*: consultas salvas em linguagem de consulta estruturada (Structured Query Language, SQL) que entregam os indicadores prontos.
- O **Hex**, plataforma de notebooks de dados, consulta o dataset com acesso de somente leitura. Há consultas prontas em [hex/consultas.sql](hex/consultas.sql).
- O **site estático** ([site/](site/)) apresenta cinco painéis, a metodologia e os downloads. Ele lê só agregados exportados das views para `site/dados/`; não tem servidor, banco de dados nem credenciais. Depois de cada coleta bem-sucedida, o workflow `site.yml` exporta os agregados, grava-os apenas se mudaram e publica o site no GitHub Pages. Endereço previsto: `https://poder-maritimo.hubstry.dev`. Detalhes em [docs/relatorio-dashboard.md](docs/relatorio-dashboard.md).

## Situação do projeto

| Componente | Situação |
|---|---|
| Coleta: Banco Mundial; Conferência das Nações Unidas sobre Comércio e Desenvolvimento (UNCTAD); Crisher & Souva, *Power at Sea 2.0* | Em operação, com manifestos e controles |
| Coleta: Agência Nacional de Transportes Aquaviários (ANTAQ) | Bloqueada: servidor de download sem resolução de DNS desde 16/12/2026 |
| Views de indicadores, frota mercante, bandeira × propriedade e poder naval | Implementadas e validadas sobre dados reais |
| Site estático com painéis, metodologia e downloads | Implementado; publicação no GitHub Pages pendente de configuração |
| Bases complementares (construção naval, registro de embarcações, séries históricas) | Em levantamento |

| View | Conteúdo |
|---|---|
| `v_painel_paises` | Um indicador por coluna, por país e ano |
| `v_elementos_mahan` | Indicadores associados a condições do poder marítimo de Mahan e a categorias analíticas complementares, com justificativa |
| `v_dependencia_fretes` | Diferença entre as participações dos serviços de transporte (todos os modais) nas importações e nas exportações de serviços; não é medida direta de dependência marítima |
| `v_brasil_navegacao` | Carga brasileira por tipo de navegação aquaviária e participação da cabotagem |

O mapeamento conceitual inicial operacionaliza parte das condições do poder marítimo identificadas por Mahan. A incorporação sistemática das categorias de Richmond é uma etapa posterior.

## Como auditar

1. Leia o código em `coleta/` e o mapeamento conceitual em `sql/02_elementos_mahan.sql`.
2. Execute a coleta sem nuvem, com Python 3.12, usando os comandos abaixo.
3. Confira o manifesto gerado (`manifesto.jsonl`). Quando os manifestos públicos estiverem disponíveis no repositório, compare os hashes dos seus arquivos com os da execução correspondente. O Secure Hash Algorithm de 256 bits (SHA-256) gera um resumo criptográfico usado para verificar a integridade de arquivos. Divergências entre execuções distintas podem decorrer de atualizações nas fontes originais.
4. Registre questionamentos metodológicos por meio das *issues* do GitHub. As decisões de modelagem estão documentadas e abertas a revisão.

Bash:

```bash
pip install -r coleta/requirements.txt
cd coleta
MODO_LOCAL=1 python executar.py
```

PowerShell:

```powershell
pip install -r coleta/requirements.txt
Set-Location coleta
$env:MODO_LOCAL = "1"
python executar.py
```

## Licenças

O código e os materiais autorais do projeto são disponibilizados sob licenças que permitem usos não comerciais, como pesquisa e ensino, e vedam o uso comercial. Os dados de terceiros permanecem sujeitos aos respectivos termos de uso.

- **Código:** [PolyForm Noncommercial 1.0.0](LICENSE).
- **Documentação, mapeamento conceitual e contribuições autorais às tabelas derivadas:** [Creative Commons Atribuição-NãoComercial 4.0 Internacional (CC BY-NC 4.0)](LICENSE-DADOS-CC-BY-NC-4.0.txt), na extensão dos direitos detidos pelo autor e observadas as condições das fontes originais.
- **Dados de terceiros:** o repositório não redistribui publicamente os arquivos brutos de terceiros. Disponibiliza o código de coleta e processamento, observados os termos de uso de cada fonte (ver [docs/fontes.md](docs/fontes.md)).

Autorizações para uso comercial dos materiais autorais do projeto podem ser solicitadas pelo endereço globaldeeptechecosystem@hubstry.dev. Permanecem aplicáveis os termos das fontes de terceiros.

## Autoria

- **Autor e responsável:** Guilherme Gonçalves Machado.
- **Infraestrutura tecnológica:** Hubstry Deep Tech.
- **Assistência computacional:** ferramentas de inteligência artificial usadas no desenvolvimento do código e da documentação, sob supervisão e responsabilidade do autor.

Como citar: ver [CITATION.cff](CITATION.cff).
