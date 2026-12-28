"""Tests for run_plink_pca — the two-step LD-pruning + PCA workflow."""

import subprocess
from unittest.mock import MagicMock

import pytest

import crohn_pipeline as cp


def test_run_plink_pca_does_two_steps(monkeypatch, tmp_path):
    """Must run --indep-pairwise prune, then --extract + --pca."""
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return MagicMock(returncode=0)

    monkeypatch.setattr(subprocess, "run", fake_run)

    vcf = str(tmp_path / "chr22.vcf.gz")
    result = cp.run_plink_pca(vcf, str(tmp_path), "22")

    assert len(calls) == 2, f"Expected 2 plink calls, got {len(calls)}"
    prune_cmd, pca_cmd = calls

    # Step 1: LD pruning
    assert "--indep-pairwise" in prune_cmd
    assert prune_cmd[prune_cmd.index("--indep-pairwise") + 1] == "200kb"
    assert "0.2" in prune_cmd  # r² threshold
    assert "--maf" in prune_cmd
    assert "0.01" in prune_cmd

    # Step 2: PCA on pruned set
    assert "--extract" in pca_cmd
    prune_idx = pca_cmd.index("--extract")
    assert pca_cmd[prune_idx + 1].endswith(".prune.in")
    assert "--pca" in pca_cmd
    assert "--maf" in pca_cmd  # re-applied at PCA step

    assert result.endswith(".eigenvec")


def test_run_plink_pca_skips_when_cached(monkeypatch, tmp_path):
    """If eigenvec already exists, no PLINK calls are made."""
    eigenvec = tmp_path / "chr22_pca.eigenvec"
    eigenvec.write_text("FID IID PC1\n")

    def fail_if_called(*args, **kwargs):
        raise AssertionError("subprocess.run should not run when cached")

    monkeypatch.setattr(subprocess, "run", fail_if_called)

    result = cp.run_plink_pca(str(tmp_path / "fake.vcf"), str(tmp_path), "22")
    assert result == str(eigenvec)
