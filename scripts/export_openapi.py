"""Offline FastAPI OpenAPI export; does not start application or expose docs."""
import argparse
import json
from pathlib import Path
from snr_server.main import create_app

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(create_app().openapi(),indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

if __name__ == "__main__":
    main()
