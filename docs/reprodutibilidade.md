# Reprodutibilidade computacional: PMB-REPRODUCIBILITY-01

## Ambiente fixado

- **Python 3.12**, Linux x86_64. É o ambiente de todos os workflows (`actions/setup-python`).
- **Dependências diretas** fixadas com `==` em `coleta/requirements.txt`.
- **Ambiente completo** (diretas e transitivas) em `coleta/requirements-lock.txt`, gerado com `uv pip compile` para o alvo do CI. O comando está no cabeçalho do arquivo.
- **Todos os workflows instalam do lock.** Os de testes, views e coleta conferem as versões instaladas com o lock (`python coleta/ambiente.py --verificar`) e falham se houver diferença. O CI publica uma anotação com a versão do Python e das dependências diretas.
- **O manifesto de cada execução** registra um evento `ambiente`, com o Python, a plataforma e as versões das dependências diretas.

Antes deste PR, as dependências usavam `>=` sem limite superior. Cada execução podia instalar versões diferentes, inclusive de versões principais novas (pandas 3, google-cloud-storage 3, py7zr 1). Em 16/12/2026, a resolução dessas versões mínimas já levava às versões agora fixadas.

## Atualizações

O Dependabot continua ativo e propõe cada atualização como troca de versão fixa. Para atualizar à mão:

1. editar a versão em `coleta/requirements.txt`;
2. regenerar o lock com o comando do cabeçalho de `coleta/requirements-lock.txt`;
3. abrir um PR; o CI confere as versões e roda os testes e a validação das views.

O teste `test_r01_dependencias_diretas_fixadas_e_iguais_ao_lock` impede que os dois arquivos divirjam.

## Imutabilidade do bucket

Cada coleta começa com um teste negativo (`coleta/teste_imutabilidade.py`), feito num objeto isolado em `testes/imutabilidade/<RUN_ID>/`, fora das pastas de dados científicos. O teste grava o objeto, tenta gravá-lo de novo com `if_generation_match=0` e exige a rejeição (HTTP 412). Depois apaga o objeto de teste. Se a sobrescrita for aceita, a coleta não roda.
