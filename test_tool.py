import unittest
from solana_tx_inspector import summarize
class T(unittest.TestCase):
 def test(self):self.assertEqual(summarize({"slot":1,"transaction":{"message":{"accountKeys":["a"]}},"meta":{"err":None,"fee":0,"preBalances":[1],"postBalances":[2]}})["status"],"ok")
