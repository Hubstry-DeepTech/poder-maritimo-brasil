"""Funções comuns: configuração, download com registro, envio ao bucket e carga no BigQuery.

Cada arquivo baixado entra num manifesto com URL, data e hash SHA-256.
O manifesto vai para o bucket e para a tabela `manifesto` do BigQuery,
de modo que qualquer pessoa pode refazer a coleta e comparar os hashes.
"""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import logging
import os
import re
import time
import unicodedata
from pathlib import Path

import requests
import yaml

RAIZ = Path(__file__).resolve().parent.parent
TMP = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "poder-maritimo"
TMP.mkdir(parents=True, exist_ok=True)

log = logging.getLogger("coleta")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

USER_AGENT = "poder-maritimo-brasil/1.0 (pesquisa academica; github.com/Hubstry-DeepTech/poder-maritimo-brasil)"


def carregar_config() -> dict:
    with open(RAIZ / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def modo_local() -> bool:
    """Com MODO_LOCAL=1, nada vai para a nuvem (útil para auditar a coleta localmente)."""
    return os.environ.get("MODO_LOCAL", "") == "1"


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def baixar(url: str, destino: Path, tentativas: int = 3, **kwargs) -> Path:
    """Baixa em streaming, com novas tentativas. Levanta exceção se falhar."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    ultimo_erro = None
    for i in range(1, tentativas + 1):
        try:
            with requests.get(url, stream=True, timeout=120,
                              headers={"User-Agent": USER_AGENT}, **kwargs) as r:
                r.raise_for_status()
                with open(destino, "wb") as f:
                    for bloco in r.iter_content(1 << 20):
                        f.write(bloco)
            log.info("baixado %s (%.1f MB)", url, destino.stat().st_size / 1e6)
            return destino
        except Exception as e:  # noqa: BLE001
            ultimo_erro = e
            log.warning("tentativa %d/%d falhou para %s: %s", i, tentativas, url, e)
            time.sleep(5 * i)
    raise RuntimeError(f"falha ao baixar {url}: {ultimo_erro}")


def nome_coluna(texto: str) -> str:
    """Normaliza cabeçalhos para o BigQuery: sem acento, minúsculas, só [a-z0-9_]."""
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    t = re.sub(r"[^0-9a-zA-Z]+", "_", t).strip("_").lower()
    if not t:
        t = "coluna"
    if t[0].isdigit():
        t = "c_" + t
    return t


def colunas_unicas(nomes: list[str]) -> list[str]:
    vistos: dict[str, int] = {}
    saida = []
    for n in nomes:
        base = nome_coluna(n)
        k = vistos.get(base, 0)
        saida.append(base if k == 0 else f"{base}_{k}")
        vistos[base] = k + 1
    return saida


class Manifesto:
    def __init__(self) -> None:
        self.itens: list[dict] = []
        self.inicio = dt.datetime.now(dt.timezone.utc).isoformat()

    def registrar(self, fonte: str, url: str, arquivo: Path, licenca: str, obs: str = "") -> None:
        self.itens.append({
            "execucao": self.inicio,
            "fonte": fonte,
            "url": url,
            "arquivo": arquivo.name,
            "bytes": arquivo.stat().st_size,
            "sha256": sha256(arquivo),
            "licenca": licenca,
            "obs": obs,
        })

    def falha(self, fonte: str, url: str, erro: str) -> None:
        self.itens.append({
            "execucao": self.inicio, "fonte": fonte, "url": url, "arquivo": None,
            "bytes": None, "sha256": None, "licenca": None, "obs": f"FALHA: {erro}"[:1000],
        })

    def salvar(self) -> Path:
        caminho = TMP / "manifesto.jsonl"
        with open(caminho, "w", encoding="utf-8") as f:
            for item in self.itens:
                linha = {k: (None if v is None else str(v)) for k, v in item.items()}
                f.write(json.dumps(linha, ensure_ascii=False) + "\n")
        return caminho

    CAMPOS = ["execucao", "fonte", "url", "arquivo", "bytes", "sha256", "licenca", "obs"]


# ---------------------------------------------------------------- nuvem

def enviar_bucket(cfg: dict, arquivo: Path, prefixo: str) -> str:
    uri = f"gs://{cfg['gcp']['bucket']}/{prefixo}/{arquivo.name}"
    if modo_local():
        log.info("[local] enviaria %s -> %s", arquivo, uri)
        return uri
    from google.cloud import storage
    cliente = storage.Client(project=cfg["gcp"]["projeto"])
    blob = cliente.bucket(cfg["gcp"]["bucket"]).blob(f"{prefixo}/{arquivo.name}")
    blob.upload_from_filename(str(arquivo), timeout=600)
    log.info("enviado %s", uri)
    return uri


def carregar_tabela(cfg: dict, uris: list[str], tabela: str, *, formato: str = "CSV",
                    esquema: list[str] | None = None, delimitador: str = ",",
                    autodetect: bool = False, anexar: bool = False) -> None:
    """Carrega arquivos do bucket numa tabela. `esquema` = colunas, todas STRING."""
    destino = f"{cfg['gcp']['projeto']}.{cfg['gcp']['dataset']}.{tabela}"
    if modo_local():
        log.info("[local] carregaria %d arquivo(s) em %s", len(uris), destino)
        return
    from google.cloud import bigquery
    bq = bigquery.Client(project=cfg["gcp"]["projeto"], location=cfg["gcp"]["regiao"])
    job_cfg = bigquery.LoadJobConfig(
        source_format=getattr(bigquery.SourceFormat, formato),
        write_disposition="WRITE_APPEND" if anexar else "WRITE_TRUNCATE",
    )
    if formato == "CSV":
        job_cfg.skip_leading_rows = 1
        job_cfg.field_delimiter = delimitador
        job_cfg.allow_quoted_newlines = True
        job_cfg.encoding = "UTF-8"
    if esquema:
        job_cfg.schema = [bigquery.SchemaField(c, "STRING") for c in esquema]
    else:
        job_cfg.autodetect = autodetect or formato != "CSV"
    job = bq.load_table_from_uri(uris, destino, job_config=job_cfg)
    job.result()
    log.info("tabela %s: %s linhas", destino, bq.get_table(destino).num_rows)


def gravar_jsonl_gz(registros, caminho: Path) -> Path:
    with gzip.open(caminho, "wt", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return caminho
