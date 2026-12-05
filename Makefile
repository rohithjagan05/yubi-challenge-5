.PHONY: run test build clean

# One-command: build Docker image and run full simulation + tests
run:
	docker build -t yubi-challenge-5 . && docker run --rm yubi-challenge-5

# Run tests locally (requires Python 3.11+ and deps installed)
test:
	pytest tests/ -v

# Run simulation locally
simulate:
	python main.py

# Install dependencies locally
install:
	pip install numpy==1.26.4 pandas==2.2.2 pytest==8.2.0

# Build Docker image only
build:
	docker build -t yubi-challenge-5 .

clean:
	rm -rf results/ __pycache__ src/**/__pycache__ .pytest_cache
