PYTHON ?= python
ANTLR_JAR ?= antlr-4.13.2-complete.jar

.PHONY: install generate test test-core test-optional compare clean

install:
	$(PYTHON) -m pip install -r requirements.txt

generate:
	java -jar $(ANTLR_JAR) -Dlanguage=Python3 -visitor -no-listener stellaLexer.g4 stellaParser.g4

test: test-core test-optional

test-core:
	$(PYTHON) compare_with_reference.py

test-optional:
	$(PYTHON) test_optional_extensions.py

compare:
	$(PYTHON) compare_with_reference.py

clean:
	$(PYTHON) -c "import os; [os.remove(f) for f in ['stellaLexer.py','stellaParser.py','stellaParserVisitor.py','stellaLexer.tokens','stellaParser.tokens','stellaLexer.interp','stellaParser.interp'] if os.path.exists(f)]"
