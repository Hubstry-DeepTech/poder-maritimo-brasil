"""Funções comuns: configuração, estados, download, manifesto, bucket e carga protegida.

Princípios (PMB-AUDIT-REMEDIATION-01):
- Cada fonte termina num estado explícito: SUCESSO, PARCIAL, FALHA ou IGNORADA.
- Cada execução tem um identificador (RUN_ID); arquivos no bucket ficam em
  pastas por execução e nunca são sobrescritos.
- Tabelas finais só são substituídas se a carga nova não reduzir a cobertura.
- Ausência de dado é NULL, nunca zero.
"""
from __future__ import annotations

import codecs
import datetime as dt
import gzip
import hashlib
import json
import logging
import os
import re
import tempfile
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import requests
import yaml

RAIZ = Path(__file__).resolve().parent.parent
TMP = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / "poder-maritimo"
TMP.mkdir(parents=True, exist_ok=True)

INICIO = dt.datetime.now(dt.timezone.utc)
# R05: reexecuções do mesmo run do GitHub têm GITHUB_RUN_ATTEMPT diferente.
RUN_ID = (f"{os.environ['GITHUB_RUN_ID']}-{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}"
          if os.environ.get("GITHUB_RUN_ID") else INICIO.strftime("local-%Y%m%dT%H%M%SZ"))
GIT_SHA = os.environ.get("GITHUB_SHA", "local")  # SHA completo

log = logging.getLogger("coleta")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

USER_AGENT = "poder-maritimo-brasil/1.1 (pesquisa academica; github.com/Hubstry-DeepTech/poder-maritimo-brasil)"

SUCESSO, PARCIAL, FALHA, IGNORADA = "SUCESSO", "PARCIAL", "FALHA", "IGNORADA"


@dataclass
class Resultado:
    """Estado de uma fonte numa execução."""
    fonte: str
    estado: str = SUCESSO
    detalhes: list[str] = field(default_factory=list)

    def rebaixar(self, novo: str, motivo: str) -> None:
        ordem = {SUCESSO: 0, PARCIAL: 1, FALHA: 2}
        if ordem.get(novo, 0) > ordem.get(self.estado, 0):
            self.estado = novo
        self.detalhes.append(motivo)


def estado_por_contagem(ok: int, total: int) -> str:
    """Todos os itens ok: SUCESSO; alguns: PARCIAL; nenhum: FALHA."""
    if total == 0 or ok == 0:
        return FALHA
    return SUCESSO if ok == total else PARCIAL


def carregar_config() -> dict:
    from seguro import validar_cfg
    with open(RAIZ / "config.yaml", encoding="utf-8") as f:
        return validar_cfg(yaml.safe_load(f))


def modo_local() -> bool:
    """Com MODO_LOCAL=1, nada vai para a nuvem e os arquivos tratados ficam em disco."""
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


def detectar_codificacao(caminho: Path) -> str:
    """UTF-8 (com ou sem BOM) se o arquivo inteiro decodificar sem erro; senão cp1252.

    A decisão fica registrada no manifesto, em vez de substituir caracteres em silêncio.
    """
    dec = codecs.getincrementaldecoder("utf-8")(errors="strict")
    try:
        with open(caminho, "rb") as f:
            for bloco in iter(lambda: f.read(1 << 20), b""):
                dec.decode(bloco)
            dec.decode(b"", final=True)
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "cp1252"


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
    """Normaliza e garante unicidade global dos nomes finais (sem colisões tipo porto_1)."""
    usados: set[str] = set()
    saida = []
    for n in nomes:
        base = nome_coluna(n)
        nome, k = base, 1
        while nome in usados:
            nome = f"{base}_{k}"
            k += 1
        usados.add(nome)
        saida.append(nome)
    return saida


_SEGREDO = re.compile(r"(\b(?:key|api_key|apikey|token|access_token|sig|signature|auth|password|secret)=)[^&#\s\"']+", re.I)
_USUARIO = re.compile(r"(https?://)[^/@\s]+@")
_BEARER = re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/-]+=*", re.I)


def sanitizar(texto: str | None, limite: int = 500) -> str | None:
    """R04: remove credenciais de URLs e mensagens antes de publicar o manifesto."""
    if texto is None:
        return None
    t = _USUARIO.sub(r"\1***@", str(texto))
    t = _SEGREDO.sub(r"\1***", t)
    t = _BEARER.sub(r"\1***", t)
    return t[:limite]


class Manifesto:
    CAMPOS = ["execucao", "run_id", "git_commit", "fonte", "estado", "url", "arquivo", "bytes",
              "sha256", "uri_bruto", "tabela", "linhas", "cobertura_ini", "cobertura_fim",
              "codificacao", "licenca", "obs"]

    def __init__(self) -> None:
        self.itens: list[dict] = []
        self.inicio = INICIO.isoformat()

    def _base(self, fonte: str, url: str) -> dict:
        d = {c: None for c in self.CAMPOS}
        d.update(execucao=self.inicio, run_id=RUN_ID, git_commit=GIT_SHA, fonte=fonte, url=url)
        return d

    def registrar(self, fonte: str, url: str, arquivo: Path, licenca: str, obs: str = "", **extra) -> dict:
        d = self._base(fonte, url)
        d.update(estado="BAIXADO", arquivo=arquivo.name, bytes=arquivo.stat().st_size,
                 sha256=sha256(arquivo), licenca=licenca, obs=obs, **extra)
        self.itens.append(d)
        return d

    def falha(self, fonte: str, url: str, erro: str) -> None:
        d = self._base(fonte, url)
        d.update(estado=FALHA, obs=f"FALHA: {erro}"[:1000])
        self.itens.append(d)

    def evento(self, fonte: str, estado: str, obs: str, **extra) -> None:
        d = self._base(fonte, "")
        d.update(estado=estado, obs=obs[:1000], **extra)
        self.itens.append(d)

    def salvar(self, destino: Path | None = None) -> Path:
        caminho = destino or (TMP / f"manifesto-{RUN_ID}.jsonl")
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as f:
            for item in self.itens:
                linha = {k: (None if item.get(k) is None else str(item[k])) for k in self.CAMPOS}
                linha["url"] = sanitizar(linha["url"])
                linha["obs"] = sanitizar(linha["obs"])
                f.write(json.dumps(linha, ensure_ascii=False) + "\n")
        return caminho


# ---------------------------------------------------------------- nuvem

def caminho_bucket(prefixo: str, nome: str) -> str:
    """Caminho imutável: <prefixo>/<RUN_ID>/<nome>."""
    return f"{prefixo}/{RUN_ID}/{nome}"


def enviar_bucket(cfg: dict, arquivo: Path, prefixo: str) -> str:
    objeto = caminho_bucket(prefixo, arquivo.name)
    uri = f"gs://{cfg['gcp']['bucket']}/{objeto}"
    if modo_local():
        log.info("[local] enviaria %s -> %s", arquivo, uri)
        return uri
    from google.cloud import storage
    cliente = storage.Client(project=cfg["gcp"]["projeto"])
    blob = cliente.bucket(cfg["gcp"]["bucket"]).blob(objeto)
    # if_generation_match=0: falha se o objeto já existir (nunca sobrescreve).
    blob.upload_from_filename(str(arquivo), timeout=600, if_generation_match=0)
    log.info("enviado %s", uri)
    return uri


def _bq(cfg: dict):
    from google.cloud import bigquery
    return bigquery.Client(project=cfg["gcp"]["projeto"], location=cfg["gcp"]["regiao"])


def _job_config(formato: str, esquema: list[str] | None, delimitador: str, escrita: str):
    from google.cloud import bigquery
    job_cfg = bigquery.LoadJobConfig(
        source_format=getattr(bigquery.SourceFormat, formato),
        write_disposition=escrita,
    )
    if formato == "CSV":
        job_cfg.skip_leading_rows = 1
        job_cfg.field_delimiter = delimitador
        job_cfg.allow_quoted_newlines = True
        job_cfg.encoding = "UTF-8"
    if esquema:
        job_cfg.schema = [bigquery.SchemaField(c, "STRING") for c in esquema]
    else:
        job_cfg.autodetect = True
    if escrita == "WRITE_APPEND":
        job_cfg.schema_update_options = [bigquery.SchemaUpdateOption.ALLOW_FIELD_ADDITION]
    return job_cfg


def anexar_tabela(cfg: dict, uris: list[str], tabela: str, *, formato: str, esquema: list[str]) -> None:
    """Anexa linhas (uso: manifesto). Novos campos são aceitos."""
    destino = f"{cfg['gcp']['projeto']}.{cfg['gcp']['dataset']}.{tabela}"
    if modo_local():
        log.info("[local] anexaria %d arquivo(s) em %s", len(uris), destino)
        return
    _bq(cfg).load_table_from_uri(uris, destino,
                                 job_config=_job_config(formato, esquema, ",", "WRITE_APPEND")).result()


@dataclass
class Cobertura:
    linhas: int
    anos: set[int]

    @property
    def ini(self) -> int | None:
        return min(self.anos) if self.anos else None

    @property
    def fim(self) -> int | None:
        return max(self.anos) if self.anos else None


def decidir_promocao(nova: Cobertura, atual: Cobertura | None, *, chaves_perdidas: int = 0,
                     duplicatas: int = 0, excecao: str | None = None,
                     tolerancia: float = 0.95) -> tuple[bool, str]:
    """Regra de proteção: a carga nova só substitui a atual se não reduzir a cobertura.

    - duplicatas nas chaves analíticas da carga nova: nunca promove (R06);
    - carga nova vazia: não promove;
    - sem tabela atual: promove;
    - combinações de chave da atual ausentes na nova (R02), anos perdidos ou linhas
      abaixo de `tolerancia` x atual: não promove, salvo exceção justificada no config.
    """
    if duplicatas:
        return False, f"carga nova com {duplicatas} duplicatas nas chaves analíticas"
    if nova.linhas == 0:
        return False, "carga nova vazia"
    if atual is None:
        return True, "tabela nova"
    perdas = []
    if chaves_perdidas:
        perdas.append(f"{chaves_perdidas} combinações de chave da tabela atual ausentes na nova")
    perdidos = atual.anos - nova.anos
    if perdidos:
        perdas.append(f"anos perdidos {sorted(perdidos)[:10]}")
    if nova.linhas < tolerancia * atual.linhas:
        perdas.append(f"{nova.linhas} linhas, abaixo de {tolerancia:.0%} das {atual.linhas} atuais")
    if perdas and excecao:
        return True, f"EXCEÇÃO JUSTIFICADA ({excecao}): " + "; ".join(perdas)
    if perdas:
        return False, "; ".join(perdas)
    return True, "cobertura mantida ou ampliada"


def _cobertura(bq, tabela_fq: str, coluna_ano: str | None) -> Cobertura | None:
    from google.api_core.exceptions import NotFound
    try:
        t = bq.get_table(tabela_fq)
    except NotFound:
        return None
    anos: set[int] = set()
    if coluna_ano and any(f.name == coluna_ano for f in t.schema):
        from seguro import consultar, ident
        q = f"SELECT DISTINCT SAFE_CAST({ident(coluna_ano)} AS INT64) AS a FROM `{tabela_fq}`"  # nosec B608
        anos = {r["a"] for r in consultar(bq, q).result() if r["a"] is not None}
    return Cobertura(linhas=t.num_rows or 0, anos=anos)


def sql_chave(chaves: list[str]) -> str:
    from seguro import ident
    chaves = [ident(c) for c in chaves]
    return "TO_JSON_STRING(STRUCT(" + ", ".join(f"CAST({c} AS STRING) AS {c}" for c in chaves) + "))"


def nome_provisoria(tabela: str) -> str:
    """R07: tabela provisória isolada por execução."""
    return f"_staging_{tabela}_{re.sub(r'[^0-9A-Za-z_]', '_', RUN_ID)}"


def carregar_protegido(cfg: dict, uris: list[str], tabela: str, *, formato: str = "CSV",
                       esquema: list[str] | None = None, delimitador: str = ",",
                       coluna_ano: str | None = None,
                       chaves: list[str] | None = None,
                       manifesto: "Manifesto | None" = None,
                       fonte: str | None = None) -> tuple[bool, str, Cobertura | None]:
    """Carrega numa tabela provisória, valida e só então promove à final.

    Antes da promoção: unicidade das chaves analíticas (R06) e preservação das
    combinações de chave da tabela atual (R02). `chaves` vem do argumento ou de
    `promocao.chaves.<tabela>` no config; exceções em `promocao.excecoes.<tabela>`.
    Com `manifesto`, registra a decisão (PROMOVIDA ou REJEITADA), o motivo e os
    resultados dos controles anteriores à promoção (C03).
    Devolve (promovida, motivo, cobertura_nova).
    """
    if modo_local():
        log.info("[local] carregaria %d arquivo(s) em %s (protegido)", len(uris), tabela)
        return True, "modo local", None
    from google.cloud import bigquery
    prom = cfg.get("promocao", {})
    chaves = chaves or prom.get("chaves", {}).get(tabela)
    excecao = prom.get("excecoes", {}).get(tabela)
    from seguro import consultar, ident, projeto
    bq = _bq(cfg)
    base = f"{projeto(cfg['gcp']['projeto'])}.{ident(cfg['gcp']['dataset'])}"
    provisoria, final = f"{base}.{ident(nome_provisoria(tabela))}", f"{base}.{ident(tabela)}"
    try:
        bq.load_table_from_uri(uris, provisoria,
                               job_config=_job_config(formato, esquema, delimitador, "WRITE_TRUNCATE")).result()
        nova = _cobertura(bq, provisoria, coluna_ano)
        atual = _cobertura(bq, final, coluna_ano)
        duplicatas = perdidas = 0
        if chaves:
            k = sql_chave(chaves)
            duplicatas = list(consultar(bq, 
                f"SELECT COUNT(*) - COUNT(DISTINCT {k}) AS n FROM `{provisoria}`").result())[0]["n"]  # nosec B608
            if atual is not None:
                perdidas = list(consultar(bq, 
                    f"SELECT COUNT(*) AS n FROM (SELECT DISTINCT {k} AS c FROM `{final}` "  # nosec B608
                    f"EXCEPT DISTINCT SELECT DISTINCT {k} AS c FROM `{provisoria}`)").result())[0]["n"]
        promover, decisao = decidir_promocao(nova, atual, chaves_perdidas=perdidas,
                                             duplicatas=duplicatas, excecao=excecao)
        motivo = (f"controles: chaves={','.join(chaves) if chaves else 'nenhuma configurada'}; "
                  f"duplicatas={duplicatas}; chaves_perdidas={perdidas}; linhas_nova={nova.linhas}; "
                  f"linhas_atual={atual.linhas if atual else 'tabela nova'} | {decisao}")
        if promover:
            bq.copy_table(provisoria, final, job_config=bigquery.CopyJobConfig(
                write_disposition="WRITE_TRUNCATE")).result()
    finally:
        bq.delete_table(provisoria, not_found_ok=True)
    log.info("tabela %s: %s (%s)", final, "promovida" if promover else "MANTIDA", motivo)
    if manifesto is not None:
        manifesto.evento(fonte or tabela, "PROMOVIDA" if promover else "REJEITADA", motivo, tabela=tabela,
                         linhas=nova.linhas, cobertura_ini=nova.ini, cobertura_fim=nova.fim)
    return promover, motivo, nova


def gravar_jsonl_gz(registros, caminho: Path) -> Path:
    with gzip.open(caminho, "wt", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return caminho


def limpar(caminho: Path) -> None:
    """Apaga arquivo temporário só fora do modo local (o auditor local precisa inspecioná-lo)."""
    if not modo_local():
        caminho.unlink(missing_ok=True)
