# Relatório PMB-REPRODUCIBILITY-01 (16/12/2026)

Coleta parcial `49879436544-1` (fontes `unctad crisher_souva`), acionada manualmente após o merge do PR de reprodutibilidade. Resultado: **sucesso**. Evidências: [`manifestos/49879436544-1.jsonl`](../manifestos/49879436544-1.jsonl), [`diagnosticos/2026-12-16-1904.md`](../diagnosticos/2026-12-16-1904.md) e as anotações públicas do job no GitHub Actions.

## R01. Versões resolvidas e instaladas

| Item | Versão |
|---|---|
| Python | 3.12.16 (Linux x86_64, glibc 2.43) |
| requests | 2.34.2 |
| PyYAML | 6.0.5 |
| py7zr | 1.1.4 |
| pandas | 3.1.2 |
| google-cloud-storage | 3.18.1 |
| google-cloud-bigquery | 3.47.2 |
| pytest | 9.2.0 |
| Pacotes no lock (diretos e transitivos) | 44, todos conferidos na instalação |

Fonte das versões: a conferência `ambiente.py --verificar` no próprio job, que lê os metadados dos pacotes instalados, e o evento `ambiente` do manifesto. Não são versões presumidas.

## R02. Validação operacional parcial

| Verificação | Resultado | Evidência |
|---|---|---|
| Extração dos 7z da UNCTAD (py7zr 1.1.4) | OK: 64.670 e 75.404 linhas, iguais à M10 | Manifesto: eventos BAIXADO e PROMOVIDA |
| Leitura do Stata (pandas 3.1.2) | OK: 5.933 e 161 linhas, iguais à M10 | Manifesto |
| Chaves analíticas | 0 duplicatas e 0 combinações perdidas nas três tabelas com chave | Motivo de promoção no manifesto (C03) |
| Upload com `if_generation_match=0` (google-cloud-storage 3.18.1) | OK: os arquivos brutos e tratados foram enviados em pastas novas da execução | Manifesto (`uri_bruto`) |
| Teste negativo de sobrescrita | **Rejeitada com HTTP 412 (Precondition Failed)**, em `testes/imutabilidade/49879436544-1/objeto-de-teste.txt`; objeto de teste apagado em seguida | Anotação pública do job |
| Views correspondentes | Sem regressão: `v_frota_bandeira` 1.686, `v_bandeira_vs_propriedade` 65, `v_poder_naval` 788, demais iguais à M10 | Manifesto |
| Controles de qualidade | 5 executados, 0 violações; 1 ignorado (ANTAQ inativa) | Manifesto |
| Falhas, parciais ou rejeições | Nenhuma | Diagnóstico, seção 3b |

## Comparação com a M10

Os quatro arquivos brutos têm o mesmo SHA-256 da M10 (`US.MerchantFleet.7z`, `US.FleetBeneficialOwners.7z` e os dois `.dta`). As fontes não mudaram entre as coletas. Com a mesma entrada, a coleta parcial reproduziu as mesmas contagens, as mesmas chaves e as mesmas views.

**Limite desta comparação.** O manifesto registra o hash dos arquivos brutos, não dos tratados. A equivalência dos valores convertidos está demonstrada por contagens, chaves e resultados das views, não por igualdade byte a byte dos CSV tratados.

## R03. PRs do Dependabot

| PR | Situação | Ação |
|---|---|---|
| #7 PyYAML ≥6.0.4 | Substituído: lock fixa 6.0.5 | Fechar |
| #8 google-cloud-storage ≥3.18.1 | Substituído: lock fixa 3.18.1, validado em nuvem | Fechar |
| #9 requests ≥2.34.2 | Substituído: lock fixa 2.34.2 | Fechar |
| #10 pandas ≥3.1.2 | Substituído: lock fixa 3.1.2, validado em nuvem | Fechar |
| #11 py7zr ≥1.1.4 | Substituído: lock fixa 1.1.4, validado em nuvem | Fechar |
| #4, #5, #6 (actions) | Independentes do lock | Merge sequencial; conferir a autenticação do `auth` v3 no `views.yml` |
