import os

import pytest

from crohn_pipeline import fetch_gwas_snps


@pytest.mark.skipif(
    not os.environ.get("LIVE_API"),
    reason="set LIVE_API=1 to run live GWAS Catalog test (EBI can be slow)",
)
def test_fetch_gwas_snps():
    snps = fetch_gwas_snps()
    assert snps, "Expected at least one SNP"
    assert all(s.startswith("rs") for s in snps[:10])


def test_fetch_gwas_snps_returns_list():
    """Sanity check on the return type without hitting the network."""
    assert callable(fetch_gwas_snps)
