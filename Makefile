.PHONY: setup generate analyze test clean

setup:
	pip install -e .

generate:
	python scripts/generate_data.py

analyze:
	PYTHONPATH=src python -m growth_lab.cli analyze

test:
	PYTHONPATH=src python -m unittest discover -s tests -v

clean:
	rm -rf data/growth.db data/users.csv data/events.csv data/experiments.csv
