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
	$(PYTHON) -m pytest -q
