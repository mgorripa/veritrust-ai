.PHONY: doctor cases test demo benchmark dashboard api clean

doctor:
	python -m veritrust doctor

cases:
	python -m veritrust cases

test:
	pytest -q

demo:
	python -m veritrust demo --case fifo_full_drop --agent rules

benchmark:
	python -m veritrust benchmark --agent rules --repeats 3 --output .veritrust/benchmark.json

dashboard:
	streamlit run src/veritrust/dashboard.py

api:
	uvicorn veritrust.api:app --host 127.0.0.1 --port 8000

clean:
	@echo 'To preserve evidence and human-review decisions, delete .veritrust manually only after archiving.'
