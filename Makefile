.PHONY: seed migrate test

migrate:
	python -m alembic upgrade head

seed: migrate
	python api/seed.py

test:
	pytest
