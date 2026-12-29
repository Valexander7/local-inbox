PYTHON ?= python3
.PHONY: demo test check verify ui desktop desktop-test matrix-test https-test bench preview

demo:
	$(PYTHON) -m localinbox demo
test:
	$(PYTHON) -m unittest discover -s tests -t . -q
check: test
	$(PYTHON) -m tools.preview --check
	$(PYTHON) -m tools.check_docs
	$(PYTHON) -m tools.exercise --cycles 40 --size 20
verify: check
	$(PYTHON) -c 'import sqlcipher3.dbapi2, mcp.server'
	$(PYTHON) -m tools.exercise --encrypted
	$(PYTHON) -m tools.readers_lab
	$(PYTHON) -m tools.https_lab
https-test:
	$(PYTHON) -m tools.https_lab
matrix-test:
	$(PYTHON) -m tools.synapse_lab
bench:
	$(PYTHON) -m tools.exercise --encrypted
preview:
	$(PYTHON) -m tools.preview
ui:
	node tools/ui-test.cjs
	node tools/report-test.cjs
desktop: build/LocalInbox
build/LocalInbox: desktop/LocalInbox.swift
	mkdir -p build
	swiftc -parse-as-library desktop/LocalInbox.swift -o build/LocalInbox
desktop-test: desktop
	$(PYTHON) -m tools.desktop_smoke
