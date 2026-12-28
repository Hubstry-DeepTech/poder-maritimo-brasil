# Fontes de dados

| Fonte | O que traz | Cobertura | Licença | Tabela no BigQuery | Situação |
|---|---|---|---|---|---|
| Banco Mundial, WDI (World Development Indicators, Indicadores de Desenvolvimento Mundial) | Comércio, conectividade marítima, peso do frete, gasto militar, população, território | 1960 em diante | CC BY 4.0; gasto militar (SIPRI) sob os [termos do SIPRI](https://www.sipri.org/about/terms-and-conditions) | `wdi` | API estável |
| UNCTADstat | Frota mercante por bandeira e por país do proprietário efetivo | 1980 em diante (bandeira); 2014 em diante (propriedade) | CC BY 3.0 IGO | `unctad_*` | Endereço validado em 16/12/2026 |
| ANTAQ, Estatístico Aquaviário | Carga por tipo de navegação (longo curso, cabotagem, interior); atracações por porto e terminal; tempos de espera, operação e estadia | 2010 em diante | Dados abertos federais | `antaq_carga`, `antaq_atracacao`, `antaq_temposatracacao` (uma tabela por ano) | **Bloqueada**: servidor de download sem resolução de DNS em 16/12/2026 |
| Crisher & Souva, Power at Sea 2.0 | Tonelagem de navios de guerra por país e ano | 1865-2025 | CC0 1.0; citação pedida pelos autores | `naval_*` | Arquivos Stata (.dta); carga implementada |

## Citações

- World Bank. *World Development Indicators*. Washington, DC. Licença CC BY 4.0.
- SIPRI. *SIPRI Military Expenditure Database*. Estocolmo: Stockholm International Peace Research Institute. doi:10.55163/CQGC9685. Obtida pelo WDI; uso comercial exige licença do SIPRI.
- UNCTAD. *UNCTADstat Data Centre*. Genebra. Fonte primária da frota: Lloyd's Register Fairplay (até 2010) e Clarksons Research (desde 2011). Licença CC BY 3.0 IGO.
- ANTAQ. *Estatístico Aquaviário*. Brasília.
- CRISHER, Brian Benjamin; SOUVA, Mark. Power at Sea 2.0: Naval Power Data 1865-2025. *International Interactions*, v. 52, n. 4, p. 707-724, 2026. doi:10.1080/03050629.2026.2678830. Dados: doi:10.7910/DVN/CW50N0.
- CRISHER, Brian Benjamin; SOUVA, Mark. Power at Sea: A Naval Power Dataset, 1865-2011. *International Interactions*, v. 40, n. 4, p. 602-629, 2014. (Citação pedida pelos autores também para a versão 2.0.)

## Lacunas conhecidas (próximas rodadas)

- **Afretamento de navios estrangeiros por empresas brasileiras.** A base de afretamento da ANTAQ mede diretamente a dependência de frotas estrangeiras. O endereço de download ainda não foi mapeado.
- **View de gargalos portuários.** Os tempos de espera por porto e ano (Atracacao + TemposAtracacao) ganham view depois da primeira coleta. Essa view é a base empírica de um futuro comparador entre rodovia e cabotagem.
- **Views da UNCTAD e da Crisher-Souva.** As tabelas brutas entram com todas as colunas como texto. As views comparativas serão escritas depois da primeira coleta, com o esquema real à vista.
- **Séries históricas da marinha mercante brasileira antes de 1980.** Exigem fontes documentais (anuários do IBGE, relatórios do Ministério dos Transportes) e digitalização.

## O que este repositório não redistribui

Os dados brutos ficam no bucket privado e nas fontes originais. O repositório publica o código que os baixa. Assim, cada fonte mantém sua licença, e qualquer pessoa pode reproduzir a coleta.
