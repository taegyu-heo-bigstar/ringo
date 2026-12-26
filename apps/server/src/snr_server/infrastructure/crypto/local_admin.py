"""Local interactive enrollment CLI. Never call through an HTTP endpoint."""
import argparse
import json
import sqlite3
import sys
from ...application.device_access import ACTIONS, APPROVAL_SECONDS, DeviceAccess
from ..persistence.database import Store
from ...settings import Settings
from .key_store import KeyStore
from .primitives import HEX_ID


def camera_id(value):
    cid = int(value)
    if not 0 < cid <= 2**63 - 1:
        raise argparse.ArgumentTypeError("Camera ID out of range")
    return cid


def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="command",required=True)
    issue=sub.add_parser("issue")
    issue.add_argument("--manual",action="store_true",help="Print secret payload to local console for manual entry")
    for cmd in ("approve","revoke"):
        sub.add_parser(cmd).add_argument("device")
    for cmd in ("init-admin", "recover-admin", "grant"):
        command = sub.add_parser(cmd)
        if cmd == "recover-admin":
            command.add_argument("lost")
        command.add_argument("device")
        command.add_argument("--camera", type=camera_id, action="append", default=[])
        if cmd == "grant":
            command.add_argument("--role", choices=("admin", "viewer"), required=True)
    allow = sub.add_parser("allow-once")
    allow.add_argument("device")
    allow.add_argument("action", choices=ACTIONS)
    allow.add_argument("--camera", type=camera_id)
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
        return
    try:
        _manage(args, settings, keys)
    except ValueError as error:
        parser.error(str(error))
    except (OSError, sqlite3.Error):
        parser.error("Local storage unavailable. Check the database and key store before retrying")


def _manage(args, settings, keys):
    if args.command == "approve":
        keys.approve(args.device)
        print("Key approved. Assign a role and camera access locally")
        return
    store = Store(settings.db_path)
    if args.command == "revoke":
        return _revoke_device(args.device, store, keys)
    store.initialize()
    access = DeviceAccess(store)
    if args.command == "list":
        items = keys.list()
        for item in items:
            grant = access.grant_for(item["device"], item["key_id"]) if item["state"] == "ACTIVE" else None
            row = store.one("SELECT revoked FROM device_access WHERE device_id=?", (item["device"],))
            item["app_access"] = ("revoked" if (row and row["revoked"]) or item["state"] == "REVOKED"
                                  else "assigned" if grant else "unassigned")
            if grant:
                item.update(role=grant.role, cameras=sorted(grant.cameras))
        print(json.dumps(items, indent=2))
        return
    key = keys.get(args.device)
    if not key:
        raise ValueError("Unknown device")
    if args.command == "init-admin":
        access.initialize_admin(key, args.camera)
    elif args.command == "recover-admin":
        # The policy row revokes the lost device in the same transaction that
        # authorizes the replacement. Key removal can be retried independently.
        access.recover_admin(args.lost, key, args.camera)
        try:
            if keys.get(args.lost):
                keys.revoke(args.lost)
        except (OSError, ValueError, KeyError, TypeError):
            print("Administrator replaced. Retry local key revocation and verify Tailnet removal.", file=sys.stderr)
            raise SystemExit(1) from None
        print("Verify Tailnet removal for the lost administrator separately.")
    elif args.command == "grant":
        access.grant(key, args.role, args.camera)
    elif args.command == "allow-once":
        access.allow_once(key, args.action, args.camera)
        print(f"Approved one request for {APPROVAL_SECONDS} seconds")
        return
    print(args.command, "completed")


def _revoke_device(device, store, keys):
    if not HEX_ID.fullmatch(device):
        raise ValueError("Invalid device ID")
    key = None
    key_read_failed = False
    try:
        key = keys.get(device)
        if key is not None and not HEX_ID.fullmatch(key["key_id"]):
            key = None
            key_read_failed = True
    except (OSError, ValueError, KeyError, TypeError):
        key = None
        key_read_failed = True

    try:
        store.initialize()
        closed = DeviceAccess(store).revoke_device(device, key["key_id"] if key else None)
    except (OSError, sqlite3.Error):
        closed = None
    except ValueError:
        if not key_read_failed:
            raise
        closed = None

    if closed is None:
        print("App permissions and playback session closure pending. Restore database access and retry revoke.")
    else:
        print(f"App access revoked. Ended {closed} active playback session(s).")
    key_pending = key_read_failed
    if key:
        try:
            keys.revoke(device)
        except (OSError, ValueError, KeyError, TypeError):
            key_pending = True
    if key_pending:
        print("Device key revocation pending. Restore key store access and retry revoke.")
    elif key is not None:
        print("Device key revoked.")
    else:
        print("No key file found for this device.")
    print("Tailnet removal requires separate operator verification. Keep remote access closed if removal is incomplete.")
    if closed is None or key_pending:
        raise SystemExit(1)

if __name__=="__main__":
    main()
