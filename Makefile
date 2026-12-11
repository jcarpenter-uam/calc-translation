.PHONY: server-test-gates server-ttft-test server-ttft-live server-prod-coverage-100
PYTHON ?= ./venv/bin/python

server-test-gates:
	cd server && $(PYTHON) -m pytest -q -c pytest.ini
	cd server && $(PYTHON) -m pytest -q -c pytest-services.ini

server-ttft-test:
	cd server && $(PYTHON) -m pytest -q -s -o addopts='' \
		tests/api/test_api_transcribe.py::test_transcribe_ttft_from_audio_to_first_soniox_token

server-ttft-live:
	cd server && RUN_LIVE_SONIOX_TTFT=1 $(PYTHON) -m pytest -q -s -o addopts='' \
		tests/api/test_api_transcribe.py::test_transcribe_ttft_live_soniox

server-prod-coverage-100:
	$(MAKE) server-ttft-test
	cd server && $(PYTHON) -m pytest -q -o addopts='' \
		--cov=calc_translation \
		--cov=main \
		--cov-report=term-missing \
		--cov-fail-under=100
