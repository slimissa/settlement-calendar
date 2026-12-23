PYTHON ?= python3

.PHONY: build validate test gate

build:
	$(PYTHON) tools/build.py

validate:
	$(PYTHON) tools/validate.py

test:
	$(PYTHON) -m pytest -q

# Every check that exists, in one command.
gate:
	$(PYTHON) tools/build.py --check
	$(PYTHON) tools/validate.py
	$(PYTHON) tools/vendor_snapshots.py --check
	$(PYTHON) tools/vendor_fpml.py --check
	$(PYTHON) tools/check_snapshot_freshness.py
	$(PYTHON) tools/check_currency_codes.py
	$(PYTHON) tools/check_country_codes.py
	$(PYTHON) tools/check_mic_codes.py
	$(PYTHON) tools/check_business_centers.py
	$(PYTHON) -m pytest -q
