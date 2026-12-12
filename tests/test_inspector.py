import json
import pathlib
import unittest
from decimal import Decimal
from unittest import mock

import solana_tx_inspector as ins

FIXTURE = json.loads((pathlib.Path(__file__).parent / "fixture_swap.json").read_text())


class SummarizeTest(unittest.TestCase):
    def test_real_jupiter_swap(self):
        s = ins.summarize(FIXTURE)
        self.assertEqual(s["status"], "success")
        self.assertEqual(s["compute_units"], 76387)
        self.assertIn("Jupiter v6", [p["name"] for p in s["programs"]])
        self.assertEqual(s["signers"], ["E1CnYE7LwGcKcHdhhuCsAVDfD5exCYLZNiN9MLdLoydS"])
        mine = [c for c in s["token_changes"] if c["owner"] == "E1CnYE7LwGcKcHdhhuCsAVDfD5exCYLZNiN9MLdLoydS"]
        self.assertEqual(mine[0]["change"], "-50121.240727")

    def test_sol_changes_balance_out_to_minus_fee(self):
        s = ins.summarize(FIXTURE)
        total = sum(Decimal(c["change_sol"]) for c in s["sol_changes"])
        self.assertEqual(total, -Decimal(s["fee_sol"]))

    def test_failed_and_new_token_account(self):
        tx = {"slot": 1, "transaction": {"message": {"accountKeys": ["a"], "instructions": []}},
              "meta": {"err": {"InstructionError": [0, "Custom"]}, "fee": 5000, "preBalances": [10], "postBalances": [10],
                       "preTokenBalances": [],
                       "postTokenBalances": [{"owner": "o", "mint": "m", "uiTokenAmount": {"amount": "1500", "decimals": 3}}]}}
        s = ins.summarize(tx)
        self.assertEqual(s["status"], "failed")
        self.assertEqual(s["token_changes"], [{"owner": "o", "mint": "m", "change": "1.5"}])


class VersionUpgradeTest(unittest.TestCase):
    def test_retries_with_version_requested_by_rpc(self):
        calls = []

        def fake(url, method, params, timeout=20):
            calls.append(params[1]["maxSupportedTransactionVersion"])
            if params[1]["maxSupportedTransactionVersion"] < 2:
                raise ins.RpcError(-32015, 'Transaction version (2) is not supported ... "maxSupportedTransactionVersion": 2')
            return FIXTURE

        with mock.patch.object(ins, "rpc_call", fake):
            self.assertEqual(ins.fetch_transaction("x", "sig", max_version=1)["slot"], FIXTURE["slot"])
        self.assertEqual(calls, [1, 2])

    def test_not_found(self):
        with mock.patch.object(ins, "rpc_call", lambda *a, **k: None):
            with self.assertRaises(LookupError):
                ins.fetch_transaction("x", "sig")


if __name__ == "__main__":
    unittest.main()
