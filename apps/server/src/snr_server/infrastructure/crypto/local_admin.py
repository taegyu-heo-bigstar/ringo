"""Local interactive enrollment CLI. Never call through an HTTP endpoint."""
import argparse
import json
import sys
from ...settings import Settings
from .key_store import KeyStore

def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="command",required=True)
    issue=sub.add_parser("issue")
    issue.add_argument("--manual",action="store_true",help="Print secret payload to local console for manual entry")
    for cmd in ("approve","revoke"):
        sub.add_parser(cmd).add_argument("device")
    sub.add_parser("list")
    args=parser.parse_args()
    settings=Settings.from_env()
    settings.validate()
    if settings.crypto_mode!="REQUIRED":
        parser.error("Local enrollment requires experimental REQUIRED mode")
    if not sys.stdout.isatty() or not sys.stdin.isatty():
        parser.error("Use a private interactive local terminal; do not pipe or record output")
    keys=KeyStore(settings.key_store_path)
    if args.command=="issue":
        payload=keys.issue(settings.public_origin or "http://127.0.0.1:8080")
        value=json.dumps(payload,separators=(",",":"))
        if args.manual:
            print(value)
        else:
            import qrcode
            qr=qrcode.QRCode(border=4)
            qr.add_data(value)
            qr.print_ascii(invert=True)
        print("Device:",payload["device"],"— valid for 60 seconds; approve locally after proof.")
    elif args.command=="list":
        print(json.dumps(keys.list(),indent=2))
    else:
        getattr(keys,args.command)(args.device)
        print(args.command,"completed")

if __name__=="__main__":
    main()
