import pytest

import synth


@pytest.fixture(scope="session")
def raw_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("raw")
    synth.write_csvs(d, n_households=400, seed=1)
    return d


@pytest.fixture(scope="session")
def tx(raw_dir):
    from handoff import data
    return data.load_all(raw_dir)
