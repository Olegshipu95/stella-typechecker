# Targets: install | generate | test | test-core | test-optional | test-stage2 | test-stage3 | compare | clean | help
# Override: make PYTHON=python3 generate

PYTHON ?= python
ANTLR_JAR ?= antlr-4.13.2-complete.jar

.PHONY: install generate test test-core test-optional test-stage2 test-stage3 compare clean help

help:
	@echo Targets:
	@echo   install       - pip install -r requirements.txt
	@echo   generate      - regenerate stellaLexer.py and stellaParser.py from .g4, needs Java and $(ANTLR_JAR)
	@echo   test          - run test-core, test-optional, test-stage2, test-stage3
	@echo   test-core     - compare_with_reference.py, needs Docker image fizruk/stella
	@echo   test-optional - test_optional_extensions.py
	@echo   test-stage2   - test_stage2.py
	@echo   test-stage3   - test_stage3.py
	@echo   compare       - same as test-core
	@echo   clean         - remove generated ANTLR Python files

install:
	$(PYTHON) -m pip install -r requirements.txt

generate:
	java -jar $(ANTLR_JAR) -Dlanguage=Python3 -visitor -no-listener stellaLexer.g4 stellaParser.g4

test: test-core test-optional test-stage2 test-stage3

test-core:
	$(PYTHON) compare_with_reference.py

test-optional:
	$(PYTHON) test_optional_extensions.py

test-stage2:
	$(PYTHON) test_stage2.py

test-stage3:
	$(PYTHON) test_stage3.py

compare:
	$(PYTHON) compare_with_reference.py

clean:
	$(PYTHON) -c "import os; [os.remove(f) for f in ['stellaLexer.py','stellaParser.py','stellaParserVisitor.py','stellaLexer.tokens','stellaParser.tokens','stellaLexer.interp','stellaParser.interp'] if os.path.exists(f)]"
