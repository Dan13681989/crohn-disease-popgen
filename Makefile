PYTHON ?= python3

.PHONY: all install plink run lint format test dashboard clean

# Fast default: install + lint + test. No network, no long-running server.
all: install lint test

install:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements-dev.txt

plink:
	@if ! command -v plink2 >/dev/null 2>&1; then \
		curl -LO https://s3.amazonaws.com/plink2-assets/plink2_mac_20250129.zip && \
		unzip -o plink2_mac_20250129.zip -d /tmp && \
		(sudo mv /tmp/plink2 /usr/local/bin/ 2>/dev/null \
			|| (mkdir -p ~/bin && mv /tmp/plink2 ~/bin/)); \
	fi
	@plink2 --version || echo "PLINK installed. Restart terminal if PATH not loaded."

run:
	$(PYTHON) crohn_pipeline.py --chrom 22 --outdir ./output

lint:
	$(PYTHON) -m flake8 . --count --max-complexity=10 --statistics
	$(PYTHON) -m black --check .

format:
	$(PYTHON) -m black .

test:
	$(PYTHON) -m pytest tests/ --cov=. --cov-report=term-missing

dashboard:
	$(PYTHON) -m streamlit run app.py

clean:
	rm -rf output/ __pycache__/ .pytest_cache/ .coverage htmlcov/ coverage.xml
