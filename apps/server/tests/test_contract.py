from snr_server.domain.contracts import load_contract, CATALOG, CLIENT_CODES
from snr_server.main import create_app

def test_public_route_compatibility():
    actual = {}
    for path, operations in create_app().openapi()["paths"].items():
        actual[path] = {}
        for method, operation in operations.items():
            successes = [int(status) for status in operation["responses"] if status.startswith("2")]
            assert len(successes) == 1
            actual[path][method] = successes[0]
    assert actual == load_contract("api-routes.json")["paths"]

def test_fault_catalog():
    contract = load_contract("fault-codes.json")
    assert len(CATALOG) == len(contract["codes"])
    assert set(CLIENT_CODES) <= set(CATALOG)
    assert all(CATALOG[k] == v["severity"] for k,v in contract["codes"].items())
    assert "PLY_FRAME_FREEZE" in CLIENT_CODES
    assert "SEC_ACCESS_DENIED" not in CLIENT_CODES
