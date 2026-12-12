# Solana TX Inspector

A zero-dependency command-line tool that explains what a Solana transaction did: status, fee, compute units, signers, programs called, and the net SOL and SPL token balance changes per account.

Useful when you debug a bot ("did my swap land, and what did it actually cost?"), check a copy-trading signal, or reconcile fills against your own records.

```
$ python3 solana_tx_inspector.py 485fS7VUqZoFCRTQGUdmAFrWwLgQifiKgnTjJ5pGkDwxvF58XUk3Yh9WVaQmfvpeeWzbNQFkb3bFoPpFcBXBZq4x
status        success
slot          480621431   version 0
fee           0.00003595 SOL   compute units 76387
signers       E1Cn…oydS
programs      Compute Budget, Associated Token Account, Jupiter v6, SPL Token, System

SOL changes
  E1Cn…oydS           0.023627205
  6zJ5…hvQK          -0.023679145
  ...

Token changes (owner, mint, amount)
  E1Cn…oydS    Ht92…pump             -50121.240727
  ...
```

## Usage

```bash
python3 solana_tx_inspector.py <SIGNATURE>            # readable summary
python3 solana_tx_inspector.py <SIGNATURE> --json     # JSON for scripts
SOLANA_RPC_URL=https://your-rpc python3 solana_tx_inspector.py <SIGNATURE>
```

Python 3.9+ and nothing else. The public RPC is rate-limited, so use your own endpoint for anything beyond occasional checks.

## Details that matter

- **Transaction versions.** Solana now has transactions above version 0. The tool requests version 1 and, if the RPC reports a newer version, retries with what the node asks for instead of failing.
- **Token changes are net per owner and mint**, computed from `preTokenBalances` and `postTokenBalances` with exact decimal arithmetic. New token accounts (no pre-balance) are handled.
- **SOL changes include the fee.** Summed across accounts they equal minus the fee, which the tests check on a real Jupiter swap.
- **Known programs are labelled** (System, SPL Token, Token-2022, Jupiter, Raydium, Orca, Meteora, Pump.fun, PumpSwap), others are shown by address.

## Tests

```bash
python3 -m unittest -v
```

Tests run offline against a real mainnet transaction fixture.

## Need more than inspection?

This tool reads one transaction at a time. Production systems need streaming, decoding and alerting at scale. [TierZero](https://tierzero.dev) builds them as client-owned software:

- [Solana wallet tracker and alerting](https://tierzero.dev/services/solana-wallet-tracker)
- [Solana copy trading bot development](https://tierzero.dev/services/solana-copytrading-bot)
- [Trade execution monitoring](https://tierzero.dev/services/trade-execution-monitoring)

Contact: info@tierzero.dev · [project form](https://tierzero.dev/contact)

## License

MIT
