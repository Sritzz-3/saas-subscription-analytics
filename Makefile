.PHONY: setup run test verify all
setup:
	python3.11 -m venv .venv
	. .venv/bin/activate && pip install -r requirements.txt
run:
	. .venv/bin/activate && MPLBACKEND=Agg python -m src.run_pipeline
test:
	. .venv/bin/activate && MPLBACKEND=Agg pytest -q
verify: test run
	@test -s outputs/results.json -a -s README.md -a -s dashboard/index.html -a -s powerbi/measures.dax
all: verify
