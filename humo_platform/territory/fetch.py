"""Descarga de capas crudas. Cada descarga queda en una carpeta nueva y no se modifica después."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from humo_platform.territory.sources import AOI_BUFFERED, OSM_HIGHWAY, Layer

PAGE_SIZE = 2000
HEADERS = {"User-Agent": "territorial-layers/1.0"}


class IncompleteDownload(RuntimeError):
    """El servicio entregó una cantidad distinta de la que declara."""


class TransientError(RuntimeError):
    """Falla del servicio que justifica reintentar."""


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=3, min=3, max=40), reraise=True,
       retry=retry_if_exception_type((requests.ConnectionError, requests.Timeout, TransientError)))
def _request(url: str, params: dict | None = None, data: dict | None = None, timeout: int = 90) -> bytes:
    r = requests.request("POST" if data else "GET", url, params=params, data=data, headers=HEADERS, timeout=timeout)
    if r.status_code == 429 or r.status_code >= 500:
        raise TransientError(f"HTTP {r.status_code} en {url}")
    r.raise_for_status()
    return r.content


def _hits(layer: Layer, params: dict) -> int:
    text = _request(layer.url, {**params, "resultType": "hits"}).decode("utf-8", "replace")
    m = re.search(r'numberMatched="(\d+)"', text)
    if not m:
        raise IncompleteDownload(f"{layer.key}: el servicio no declara numberMatched")
    return int(m.group(1))


def _wfs(layer: Layer) -> tuple[dict[str, bytes], int, int, dict]:
    bbox = ",".join(map(str, AOI_BUFFERED)) + ",EPSG:4326"
    params = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": layer.source_layer, "bbox": bbox}
    expected = _hits(layer, params)
    files, ids = {}, []
    while len(ids) < expected:
        page = _request(layer.url, {**params, "outputFormat": "application/json", "count": PAGE_SIZE, "startIndex": len(ids)})
        got = [f["id"] for f in json.loads(page)["features"]]
        if not got:
            break
        files[f"page_{len(files):03d}.json"] = page
        ids += got
    if len(set(ids)) != len(ids):
        raise IncompleteDownload(f"{layer.key}: la paginación repitió registros")
    if _hits(layer, params) != expected:
        raise IncompleteDownload(f"{layer.key}: la capa cambió durante la descarga")
    return files, expected, len(ids), {"params": params}


def _csv(layer: Layer) -> tuple[dict[str, bytes], int, int, dict]:
    body = _request(layer.url)
    csv.field_size_limit(10**9)
    n = sum(1 for _ in csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))
    # La fuente no publica un total independiente: se registra lo recibido y expected_count queda nulo.
    return {"data.csv": body}, None, n, {}


def _overpass(layer: Layer) -> tuple[dict[str, bytes], int, int, dict]:
    w, s, e, n = AOI_BUFFERED
    query = f'[out:json][timeout:180];way["highway"~"{OSM_HIGHWAY}"]({s},{w},{n},{e});out count;out meta geom;'
    body = _request(layer.url, data={"data": query}, timeout=240)
    doc = json.loads(body)
    if doc.get("remark"):
        raise IncompleteDownload(f"{layer.key}: {doc['remark']}")
    expected = int(next(x for x in doc["elements"] if x["type"] == "count")["tags"]["ways"])
    got = sum(x["type"] == "way" for x in doc["elements"])
    return {"data.json": body}, expected, got, {"query": query, "osm_base": doc["osm3s"]["timestamp_osm_base"]}


FETCHERS = {"wfs": _wfs, "csv_geojson": _csv, "overpass": _overpass}


def fetch_layer(layer: Layer, data_dir: Path) -> Path:
    """Descarga una capa completa o falla sin dejar nada a medias."""
    files, expected, got, extra = FETCHERS[layer.kind](layer)
    if expected is not None and got != expected:
        raise IncompleteDownload(f"{layer.key}: {got} registros de {expected}")
    now = datetime.now(timezone.utc)
    out = data_dir / layer.schema / "raw" / layer.key / now.strftime("%Y%m%dT%H%M%SZ")
    tmp = out.with_name("tmp_" + out.name)
    tmp.mkdir(parents=True)
    try:
        for name, body in files.items():
            (tmp / name).write_bytes(body)
        meta = {
            "layer_key": layer.key, "source_url": layer.url, "source_layer_name": layer.source_layer,
            "retrieved_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "expected_count": expected, "retrieved_count": got,
            "files": {k: {"bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()} for k, v in files.items()}, **extra,
        }
        (tmp / "fetch.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.rename(out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def latest_raw(layer: Layer, data_dir: Path) -> Path:
    runs = sorted((data_dir / layer.schema / "raw" / layer.key).glob("2*"))
    if not runs:
        raise FileNotFoundError(f"Sin descarga de {layer.key}")
    return runs[-1]
