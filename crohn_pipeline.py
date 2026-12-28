#!/usr/bin/env python3
"""Crohn's Disease Population Genetics Pipeline.

Fetches GWAS SNPs, downloads 1000 Genomes data, runs PCA, and plots results.
"""

import argparse
import os
import subprocess
import sys
from typing import List

import matplotlib.pyplot as plt
import pandas as pd
import requests

# GWAS Catalog REST API v2.  The legacy v1 API (/gwas/rest/api/...) was
# retired in August 2026 and now answers HTTP 410 Gone.
# Crohn disease was EFO_0000384 in v1; the Catalog now annotates it with
# MONDO_0005011.
GWAS_API = "https://www.ebi.ac.uk/gwas/rest/api/v2"
TRAIT_TO_EFO = {
    "crohn's disease": "MONDO_0005011",
    "crohn disease": "MONDO_0005011",
}


# ----------------------------------------------------------------------
# 1. Fetch Crohn's-associated SNPs from GWAS Catalog
# ----------------------------------------------------------------------
def _resolve_efo_id(trait: str) -> str:
    """Map a free-text trait name to a GWAS Catalog EFO/MONDO id."""
    key = trait.strip().lower()
    if key in TRAIT_TO_EFO:
        return TRAIT_TO_EFO[key]

    resp = requests.get(
        f"{GWAS_API}/efo-traits",
        params={"efo_trait": trait},
        timeout=30,
    )
    resp.raise_for_status()
    traits = resp.json().get("_embedded", {}).get("efo_traits", [])
    if not traits:
        raise ValueError(f"No GWAS Catalog trait matches {trait!r}")
    return traits[0]["efo_id"]


def fetch_gwas_snps(trait: str = "Crohn's disease", max_snps: int = 100) -> List[str]:
    """Return rsIDs associated with ``trait`` from the GWAS Catalog API v2.

    Paginates ``/v2/associations?efo_id=...`` (the API caps ``size`` at
    500) and reads each association's rsID from its ``snp_allele`` list.
    """
    efo_id = _resolve_efo_id(trait)
    snps: List[str] = []
    seen = set()
    page = 0
    # 500 is the API maximum but EBI is slow at that size; 100 balances
    # pagination overhead with response latency and survives the 60s timeout.
    size = 100

    while len(snps) < max_snps:
        resp = requests.get(
            f"{GWAS_API}/associations",
            params={"efo_id": efo_id, "size": size, "page": page},
            timeout=60,
        )
        resp.raise_for_status()
        body = resp.json()
        for assoc in body.get("_embedded", {}).get("associations", []):
            for allele in assoc.get("snp_allele", []):
                rsid = allele.get("rs_id")
                if rsid and rsid.startswith("rs") and rsid not in seen:
                    seen.add(rsid)
                    snps.append(rsid)

        paging = body.get("page", {})
        if page >= paging.get("totalPages", 1) - 1:
            break
        page += 1

    return snps[:max_snps]


# ----------------------------------------------------------------------
# 2. Download 1000 Genomes phase3 VCF for a chromosome
# ----------------------------------------------------------------------
def download_1000g_data(chrom: str, outdir: str) -> str:
    chrom = chrom.lstrip("chr")
    base_url = "ftp://ftp.1000genomes.ebi.ac.uk/vol1/ftp/release/20130502/"
    vcf_file = (
        f"ALL.chr{chrom}.phase3_shapeit2_mvncall_integrated_v5b."
        "20130502.genotypes.vcf.gz"
    )
    vcf_path = os.path.join(outdir, vcf_file)
    if os.path.exists(vcf_path) and os.path.exists(vcf_path + ".tbi"):
        print(f"VCF already exists: {vcf_path}")
        return vcf_path

    url = base_url + vcf_file
    print(f"Downloading {url} ...")
    try:
        subprocess.run(["wget", "-P", outdir, url], check=True)
        subprocess.run(["wget", "-P", outdir, url + ".tbi"], check=True)
    except Exception:
        subprocess.run(["curl", "-o", vcf_path, url], check=True)
        subprocess.run(["curl", "-o", vcf_path + ".tbi", url + ".tbi"], check=True)
    return vcf_path


# ----------------------------------------------------------------------
# 3. Run PCA using PLINK 2.0
# ----------------------------------------------------------------------
def run_plink_pca(vcf_path: str, outdir: str, chrom: str) -> str:
    """Run two-step LD-pruned PCA with PLINK 2.0.

    Step 1 --indep-pairwise 200kb 1 0.2 --maf 0.01 → chr{chrom}_prune.prune.in
    Step 2 --extract prune.in --maf 0.01 --pca 10 → chr{chrom}_pca.eigenvec

    PCA assumes independent markers; running it on all variants (as the
    v1.0 code did) biases the top components toward high-LD regions such
    as the MHC. Pruning brings r^2 between retained variants below 0.2.
    """
    prefix = os.path.join(outdir, f"chr{chrom}_pca")
    out_eigenvec = prefix + ".eigenvec"
    if os.path.exists(out_eigenvec):
        print(f"PCA output already exists: {out_eigenvec}")
        return out_eigenvec

    prune_prefix = os.path.join(outdir, f"chr{chrom}_prune")
    prune_cmd = [
        "plink2",
        "--vcf",
        vcf_path,
        "--maf",
        "0.01",
        "--indep-pairwise",
        "200kb",
        "1",
        "0.2",
        "--out",
        prune_prefix,
    ]
    try:
        subprocess.run(prune_cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"PLINK 2.0 LD-pruning error: {e}", file=sys.stderr)
        sys.exit(1)

    pca_cmd = [
        "plink2",
        "--vcf",
        vcf_path,
        "--extract",
        prune_prefix + ".prune.in",
        "--maf",
        "0.01",
        "--pca",
        "10",
        "--out",
        prefix,
    ]
    try:
        subprocess.run(pca_cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"PLINK 2.0 PCA error: {e}", file=sys.stderr)
        sys.exit(1)
    return out_eigenvec


# ----------------------------------------------------------------------
# 4. Plot PCA with population labels
# ----------------------------------------------------------------------
def plot_pca(eigenvec_path: str, outdir: str):
    df_pca = pd.read_csv(eigenvec_path, sep=r"\s+", header=None)
    ncols = len(df_pca.columns)
    base_cols = ["FID", "IID"]
    pc_cols = [f"PC{i}" for i in range(1, ncols - 1)]
    df_pca.columns = base_cols + pc_cols

    pop_url = (
        "ftp://ftp.1000genomes.ebi.ac.uk/vol1/ftp/release/20130502/"
        "integrated_call_samples_v3.20130502.ALL.panel"
    )
    pop_file = os.path.join(outdir, "integrated_call_samples_v3.20130502.ALL.panel")
    if not os.path.exists(pop_file):
        try:
            subprocess.run(["wget", "-P", outdir, pop_url], check=True)
        except Exception:
            subprocess.run(["curl", "-o", pop_file, pop_url], check=True)

    try:
        df_pop = pd.read_csv(pop_file, sep="\t", header=0)
        if len(df_pop.columns) > 4:
            df_pop = df_pop.iloc[:, :4]
        df_pop.columns = ["sample", "pop", "super_pop", "gender"]
    except Exception:
        df_pop = pd.read_csv(pop_file, sep="\t", header=None)
        df_pop = df_pop.iloc[:, :4]
        df_pop.columns = ["sample", "pop", "super_pop", "gender"]

    df_merged = pd.merge(df_pca, df_pop, left_on="IID", right_on="sample", how="inner")
    fig, ax = plt.subplots(figsize=(10, 8))
    pops = df_merged["super_pop"].unique()
    if len(pops) == 0:
        print("Warning: No super_pop labels found.")
        ax.scatter(df_merged["PC1"], df_merged["PC2"], alpha=0.7, s=20, color="gray")
    else:
        for pop in pops:
            subset = df_merged[df_merged["super_pop"] == pop]
            ax.scatter(subset["PC1"], subset["PC2"], label=pop, alpha=0.7, s=20)
        ax.legend()
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    ax.set_title("1000 Genomes PCA (Crohn's GWAS SNPs)")
    ax.grid(True, linestyle="--", alpha=0.4)
    out_png = os.path.join(outdir, "chr22_pca.png")
    plt.savefig(out_png, dpi=150, bbox_inches="tight")
    print(f"PCA plot saved to {out_png}")


# ----------------------------------------------------------------------
# 5. Main
# ----------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="Crohn's disease population genetics pipeline"
    )
    parser.add_argument("--chrom", type=str, default="22", help="Chromosome to analyze")
    parser.add_argument("--outdir", type=str, default="./", help="Output directory")
    args = parser.parse_args()

    chrom = args.chrom
    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)

    print("Step 1: Fetching GWAS SNPs...")
    snps = fetch_gwas_snps("Crohn's disease")
    print(f"Found {len(snps)} Crohn's-associated SNPs")
    with open(os.path.join(outdir, "crohn_snps.txt"), "w") as f:
        for snp in snps:
            f.write(snp + "\n")

    print("Step 2: Downloading 1000 Genomes data...")
    vcf_path = download_1000g_data(chrom, outdir)

    print("Step 3: Running PCA...")
    eigenvec_path = run_plink_pca(vcf_path, outdir, chrom)

    print("Step 4: Plotting PCA...")
    plot_pca(eigenvec_path, outdir)

    print("Pipeline complete! All outputs are in:", outdir)


if __name__ == "__main__":
    main()
