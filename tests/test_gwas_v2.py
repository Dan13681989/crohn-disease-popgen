"""Offline tests for the GWAS Catalog REST API v2 client."""

import crohn_pipeline as cp


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def test_fetch_gwas_snps_parses_v2_associations(monkeypatch):
    payload = {
        "_embedded": {
            "associations": [
                {"snp_allele": [{"rs_id": "rs2066844", "effect_allele": "T"}]},
                {"snp_allele": [{"rs_id": "rs2066845", "effect_allele": "G"}]},
                {"snp_allele": [{"rs_id": "rs2066845", "effect_allele": "G"}]},
            ]
        },
        "page": {"size": 100, "totalElements": 3, "totalPages": 1, "number": 0},
    }
    seen = {}

    def fake_get(url, params=None, timeout=None):
        assert url == f"{cp.GWAS_API}/associations"
        seen.update(params or {})
        return _FakeResponse(payload)

    monkeypatch.setattr(cp.requests, "get", fake_get)

    snps = cp.fetch_gwas_snps("Crohn's disease")

    assert snps == ["rs2066844", "rs2066845"]
    assert seen["efo_id"] == "MONDO_0005011"
    assert seen["size"] == 100
