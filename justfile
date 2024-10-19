# test everything
test-all:
    PYTHONPATH=$(pwd) pytest -s

# run a specific test
test TEST:
    PYTHONPATH=$(pwd) pytest -s {{TEST}}