"""Load the checked-in shared contract, not a duplicated Python catalog."""
import json
import os
from pathlib import Path

def contract_dir():
    override = os.environ.get("SNR_CONTRACT_DIR")
    if override:
        return Path(override)
    # Source checkout: apps/server/src/snr_server/domain/contracts.py
    return Path(__file__).resolve().parents[5] / "contracts"

def load_contract(name):
    with (contract_dir() / name).open(encoding="utf-8") as source:
        return json.load(source)

FAULT_CONTRACT = load_contract("fault-codes.json")
CATALOG = {code: entry["severity"] for code, entry in FAULT_CONTRACT["codes"].items()}
CLIENT_CODES = frozenset(code for code, entry in FAULT_CONTRACT["codes"].items()
                         if entry["client_reportable"])
