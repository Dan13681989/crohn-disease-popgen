# Crohn's Disease Population Genetics

A complete tool for population genetics analysis of Crohn's disease, including:
- Download 1000 Genomes data
- PCA projection
- Polygenic Risk Score (PRS) calculator
- Interactive Streamlit dashboard

## Usage
1. Install dependencies: `pip install -r requirements.txt`
2. Run pipeline: `python crohn_pipeline.py --chrom 22 --outdir ./output`
3. Launch dashboard: `streamlit run app.py`

## Known limitations

The pipeline is a working demonstration, not a research-grade PRS or
ancestry-analysis tool. Specific gaps:

- **PRS method is a simple weighted sum.** No LD adjustment, no effect-size
  shrinkage (LDpred2, PRS-CS), no cross-ancestry correction beyond
  per-super-population z-scoring. See Choi, Mak & O'Reilly (2020)
  https://doi.org/10.1038/s41596-020-0353-1 for the research-standard methods.
- **PCA is LD-pruned but not long-range-LD-filtered.** `run_plink_pca` runs
  `--indep-pairwise 200kb 1 0.2 --maf 0.01` before `--pca`. Known long-range
  LD regions (e.g. the MHC on chr6, chr8 inversion) are not excluded. For
  MHC-sensitive analyses, add `--exclude range LRLD_GRCh38.txt` (see
  https://www.cog-genomics.org/plink/2.0/other).
- **GWAS weights are GWAS Catalog top associations (~100 SNPs), not
  genome-wide summary statistics.** For a Crohn's-specific PRS with full
  signal, use the IIBDGC summary statistics and pass them via a local
  weights file. The Catalog is a curated subset, fine for a demo.
- **European-biased weights.** GWAS Catalog weights are dominated by
  European cohorts. A PRS transferred across ancestries requires PC
  residualisation and multi-ancestry methods (LDpred2-multi, PRS-CSx).
- **Live GWAS test depends on EBI uptime.** `test_fetch_gwas_snps` is
  skipped by default; set `LIVE_API=1` to run it. CI does not need it.

