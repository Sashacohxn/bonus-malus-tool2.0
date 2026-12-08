# Reproduce the whole project:  make all
# Python >= 3.11 is required. If `python3` is older, create the venv with e.g.
#   uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
PY := $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3)
export PYTHONPATH := src

.PHONY: all setup data estimate analysis test app clean

all: data estimate analysis test

setup:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

data:
	$(PY) -m bmtool.pipeline data

estimate:
	$(PY) -m bmtool.pipeline estimate

analysis:
	$(PY) -m bmtool.pipeline analysis

test:
	$(PY) -m pytest -q

app:
	$(PY) -m streamlit run app/streamlit_app.py

clean:
	rm -rf data/processed/*.parquet figures/*.png .pytest_cache
