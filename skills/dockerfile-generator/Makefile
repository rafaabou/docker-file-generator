.PHONY: test lint check-deps verify

test:
	bash tests/smoke.sh

lint:
	bash scripts/verify.sh --syntax-only

check-deps:
	bash scripts/generate.sh --check-deps

verify:
	bash scripts/verify.sh
