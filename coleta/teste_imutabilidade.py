"""Teste negativo de sobrescrita no bucket (PMB-REPRODUCIBILITY-01, R02).

Usa um objeto de teste isolado, testes/imutabilidade/<RUN_ID>.txt, fora das pastas
de dados científicos (bruto/, tratado/, manifestos/):
  1. envia com if_generation_match=0 (deve funcionar: o objeto não existe);
  2. tenta enviar de novo com o mesmo nome (deve ser REJEITADO com 412);
  3. apaga o objeto de teste.
Falha (saída 1) se a segunda gravação for aceita.
"""
from __future__ import annotations

import sys

from comum import RUN_ID, carregar_config, caminho_bucket


def executar_teste(bucket) -> tuple[bool, str]:
    """Devolve (protecao_ok, descricao). `bucket` é um google.cloud.storage.Bucket."""
    from google.api_core.exceptions import PreconditionFailed
    objeto = caminho_bucket("testes/imutabilidade", "objeto-de-teste.txt")
    blob = bucket.blob(objeto)
    blob.upload_from_string(f"teste de imutabilidade {RUN_ID}\n", if_generation_match=0)
    try:
        bucket.blob(objeto).upload_from_string("tentativa de sobrescrita\n", if_generation_match=0)
        resultado = (False, f"FALHA: a sobrescrita de {objeto} foi aceita")
    except PreconditionFailed:
        resultado = (True, f"sobrescrita de {objeto} rejeitada com 412 (Precondition Failed)")
    finally:
        bucket.blob(objeto).delete()
    return resultado


def main() -> int:
    from google.cloud import storage
    cfg = carregar_config()
    bucket = storage.Client(project=cfg["gcp"]["projeto"]).bucket(cfg["gcp"]["bucket"])
    ok, descricao = executar_teste(bucket)
    nivel = "notice" if ok else "error"
    print(f"::{nivel} title=teste de imutabilidade::{descricao}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
