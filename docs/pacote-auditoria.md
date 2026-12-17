# Pacote privado de auditoria (PMB-PACOTE-AUDITORIA-01)

O pacote permite que um auditor independente reconcilie a cadeia interna: tabelas tratadas, views analíticas e linhagem das execuções. Ele não é publicado no GitHub nem gravado em bucket. O responsável o gera no Cloud Shell e o entrega diretamente ao auditor.

## O que entra

Treze views `aud_*`, no dataset `poder_maritimo_auditoria`, com SQL em [sql/auditoria/](../sql/auditoria/). Cada uma enumera as colunas de saída e lê só objetos de origem aprovados:

- quatro tabelas tratadas (Banco Mundial, duas da UNCTAD e a base naval), restritas aos países da comparação;
- `aud_linhagem`: para cada fonte, só as execuções que alimentaram a versão atual (fonte, data, ID da execução, commit, URL pública, arquivo, tamanho, SHA-256 e licença), sem caminhos internos do bucket e sem texto livre;
- espelhos das oito views analíticas dos painéis.

## Controle de acesso (aplicado no Google Cloud)

`infra/auditoria_iam.sh` só verifica, por padrão. Com `APLICAR=1`, aplica uma vez:

- cada view `aud_*` autorizada individualmente no dataset de origem; o dataset inteiro nunca é autorizado;
- conta `pmb-auditoria-leitura`, sem chave JSON, com leitura só das views `aud_*`, permissão para executar consultas e acesso a metadados só dos objetos de origem auditados;
- permissão de personificação dessa conta só para o administrador.

A homologação (`python3 coleta/pacote_auditoria.py --homologar`) prova que a conta lê uma view aprovada e recebe acesso negado na tabela e na view de origem.

## Garantias do pacote

- **Lista fechada.** Colunas recebidas diferentes das enumeradas abortam o pacote.
- **Consistência.** Uma impressão digital da origem (modificação e linhas das tabelas, SHA-256 do SQL das views, linhagem) é tomada antes e depois. Qualquer diferença descarta o pacote.
- **Custo.** A estimativa por simulação (dry run) abaixo de 1 GiB é só condição para começar, não teto de faturamento. Cada consulta tem limite próprio de 5 GiB faturáveis. Os bytes faturados de cada consulta e o total vão para `MANIFESTO-AUDITORIA.json`. A cota do projeto não foi alterada.
- **Integridade.** Dentro do ZIP ficam CSVs ordenados com SHA-256 próprio, esquemas, SQL efetivamente aplicado e o manifesto. O SHA-256 do ZIP fica fora dele, em `<nome>.zip.sha256`.
- **Sem segredos.** Antes de zipar, o roteiro procura padrões de credencial e caminhos `gs://` e aborta se achar algum.

## Execução (Cloud Shell, depois da aplicação do IAM)

```
git clone https://github.com/Hubstry-DeepTech/poder-maritimo-brasil.git
cd poder-maritimo-brasil
pip install --user google-cloud-bigquery==3.47.2
python3 coleta/pacote_auditoria.py --homologar
python3 coleta/pacote_auditoria.py
cloudshell download pmb-pacote-auditoria-*.zip
cloudshell download pmb-pacote-auditoria-*.zip.sha256
```

A federação com o GitHub Actions fica fora desta rodada.
