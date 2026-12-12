#!/usr/bin/env python3
"""Inspect a Solana transaction: status, fee, compute units, SOL and token balance changes.

Zero dependencies (Python 3.9+ standard library only).

    python3 solana_tx_inspector.py <SIGNATURE>
    python3 solana_tx_inspector.py <SIGNATURE> --json
    SOLANA_RPC_URL=https://your-rpc python3 solana_tx_inspector.py <SIGNATURE>
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from decimal import Decimal

LAMPORTS_PER_SOL = Decimal(10) ** 9
DEFAULT_RPC = "https://api.mainnet-beta.solana.com"
# Newest transaction version we ask for first; the RPC tells us if it needs a newer one.
DEFAULT_MAX_VERSION = 1

KNOWN_PROGRAMS = {
    "11111111111111111111111111111111": "System",
    "ComputeBudget111111111111111111111111111111": "Compute Budget",
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA": "SPL Token",
    "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb": "Token-2022",
    "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL": "Associated Token Account",
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4": "Jupiter v6",
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": "Raydium AMM v4",
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK": "Raydium CLMM",
    "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C": "Raydium CPMM",
    "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc": "Orca Whirlpool",
    "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo": "Meteora DLMM",
    "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P": "Pump.fun",
    "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA": "PumpSwap",
}


class RpcError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(f"RPC error {code}: {message}")
        self.code, self.message = code, message


def rpc_call(url: str, method: str, params: list, timeout: float = 20) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.load(resp)
    if "error" in payload:
        raise RpcError(payload["error"].get("code", 0), payload["error"].get("message", ""))
    return payload.get("result")


def fetch_transaction(url: str, signature: str, max_version: int = DEFAULT_MAX_VERSION, commitment: str = "confirmed") -> dict:
    """getTransaction that upgrades maxSupportedTransactionVersion when the RPC asks for it."""
    for _ in range(3):
        opts = {"encoding": "jsonParsed", "maxSupportedTransactionVersion": max_version, "commitment": commitment}
        try:
            result = rpc_call(url, "getTransaction", [signature, opts])
        except RpcError as e:
            wanted = re.search(r'"maxSupportedTransactionVersion":\s*(\d+)', e.message)
            if e.code == -32015 and wanted and int(wanted.group(1)) > max_version:
                max_version = int(wanted.group(1))
                continue
            raise
        if result is None:
            raise LookupError("transaction not found (check the signature, the cluster and the commitment level)")
        return result
    raise RuntimeError("could not agree on a transaction version with the RPC")


def _account_keys(tx: dict) -> list[str]:
    keys = []
    for k in tx.get("transaction", {}).get("message", {}).get("accountKeys", []):
        keys.append(k if isinstance(k, str) else k.get("pubkey"))
    return keys


def _signers(tx: dict) -> list[str]:
    out = []
    for k in tx.get("transaction", {}).get("message", {}).get("accountKeys", []):
        if isinstance(k, dict) and k.get("signer"):
            out.append(k["pubkey"])
    return out


def token_changes(meta: dict) -> list[dict]:
    """Net token balance change per (owner, mint) from pre/postTokenBalances."""
    def index(rows):
        out = {}
        for r in rows or []:
            key = (r.get("owner"), r["mint"])
            amt = Decimal(r["uiTokenAmount"]["amount"])
            dec = int(r["uiTokenAmount"]["decimals"])
            prev = out.get(key, (Decimal(0), dec))
            out[key] = (prev[0] + amt, dec)
        return out

    pre, post = index(meta.get("preTokenBalances")), index(meta.get("postTokenBalances"))
    changes = []
    for key in sorted(set(pre) | set(post), key=lambda k: (str(k[0]), k[1])):
        dec = (post.get(key) or pre.get(key))[1]
        delta = post.get(key, (Decimal(0), dec))[0] - pre.get(key, (Decimal(0), dec))[0]
        if delta != 0:
            changes.append({"owner": key[0], "mint": key[1], "change": str(delta / (Decimal(10) ** dec))})
    return changes


def summarize(tx: dict) -> dict:
    meta = tx.get("meta") or {}
    keys = _account_keys(tx)
    sol = []
    for i, (a, b) in enumerate(zip(meta.get("preBalances", []), meta.get("postBalances", []))):
        if a != b and i < len(keys):
            sol.append({"account": keys[i], "change_sol": str((Decimal(b) - Decimal(a)) / LAMPORTS_PER_SOL)})
    programs = []
    for ix in tx.get("transaction", {}).get("message", {}).get("instructions", []):
        pid = ix.get("programId")
        if pid and pid not in programs:
            programs.append(pid)
    return {
        "slot": tx.get("slot"),
        "block_time": tx.get("blockTime"),
        "version": tx.get("version"),
        "status": "success" if meta.get("err") is None else "failed",
        "error": meta.get("err"),
        "fee_sol": str(Decimal(meta.get("fee", 0)) / LAMPORTS_PER_SOL),
        "compute_units": meta.get("computeUnitsConsumed"),
        "signers": _signers(tx),
        "programs": [{"id": p, "name": KNOWN_PROGRAMS.get(p, "")} for p in programs],
        "sol_changes": sol,
        "token_changes": token_changes(meta),
    }


def short(addr: str | None) -> str:
    if not addr:
        return "?"
    return addr if len(addr) <= 12 else f"{addr[:4]}…{addr[-4:]}"


def render(s: dict) -> str:
    lines = [
        f"status        {s['status']}" + (f"  ({s['error']})" if s["error"] else ""),
        f"slot          {s['slot']}   version {s['version']}",
        f"fee           {s['fee_sol']} SOL   compute units {s['compute_units']}",
        f"signers       {', '.join(short(x) for x in s['signers'])}",
        "programs      " + ", ".join(p["name"] or short(p["id"]) for p in s["programs"]),
        "",
        "SOL changes",
    ]
    lines += [f"  {short(c['account']):12} {c['change_sol']:>18}" for c in s["sol_changes"]] or ["  none"]
    lines += ["", "Token changes (owner, mint, amount)"]
    lines += [f"  {short(c['owner']):12} {short(c['mint']):12} {c['change']:>22}" for c in s["token_changes"]] or ["  none"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("signature")
    p.add_argument("--rpc-url", default=os.getenv("SOLANA_RPC_URL", DEFAULT_RPC))
    p.add_argument("--commitment", default="confirmed", choices=["confirmed", "finalized"])
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    a = p.parse_args(argv)
    try:
        s = summarize(fetch_transaction(a.rpc_url, a.signature, commitment=a.commitment))
    except (RpcError, LookupError, RuntimeError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(s, indent=2) if a.json else render(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
