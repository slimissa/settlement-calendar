PYTHON ?= python3

.PHONY: build validate test gate

build:
	$(PYTHON) tools/build.py

validate:
	$(PYTHON) tools/validate.py

test:
	$(PYTHON) -m pytest -q

# The same commands, in the same order, as .github/workflows/validate.yml.
gate:
	$(PYTHON) tools/derive_verification.py --check
	$(PYTHON) tools/build.py --check
	$(PYTHON) tools/validate.py
	$(PYTHON) tools/check_verification.py
	$(PYTHON) tools/sync_wrappers.py --check
	$(PYTHON) tools/vendor_snapshots.py --check
	$(PYTHON) tools/vendor_fpml.py --check
	$(PYTHON) tools/check_snapshot_freshness.py
	$(PYTHON) tools/check_currency_codes.py
	$(PYTHON) tools/check_country_codes.py
	$(PYTHON) tools/check_mic_codes.py
	$(PYTHON) tools/check_business_centers.py
	$(PYTHON) tools/check_recheck_dates.py
	$(PYTHON) tools/check_expiring_sources.py
	$(PYTHON) tools/check_stale_verifications.py
	$(PYTHON) tools/update_facts.py --check
	$(PYTHON) tools/check_doc_facts.py
	$(PYTHON) tools/check_mojibake.py
	$(PYTHON) tools/check_author_name.py
	$(PYTHON) tools/check_doc_links.py
	$(PYTHON) tools/check_changelog_order.py
	$(PYTHON) tools/check_release_claims.py
	$(PYTHON) tools/check_rules_refs.py
	$(PYTHON) tools/gen_sentinel_sources.py --check
	$(PYTHON) tools/check_version_consistency.py
	$(PYTHON) -m pytest -q
