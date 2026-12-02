.PHONY: test lint check install uninstall

test:
	python3 -m unittest discover -s tests -q

lint:
	python3 scripts/lint_skills.py

check: lint test

install:
	python3 scripts/install.py

uninstall:
	python3 scripts/install.py --uninstall
