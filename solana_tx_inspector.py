import argparse,json,os,urllib.request
L=10**9
def summarize(x):
 m=x.get("meta") or {};q=(x.get("transaction") or {}).get("message") or {};k=[a if isinstance(a,str) else a.get("pubkey") for a in q.get("accountKeys",[])];return {"slot":x.get("slot"),"status":"ok" if m.get("err") is None else "failed","fee_sol":m.get("fee",0)/L,"sol_changes":[{"account":k[i],"sol":(b-a)/L} for i,(a,b) in enumerate(zip(m.get("preBalances",[]),m.get("postBalances",[]))) if a!=b]}
def main():
 p=argparse.ArgumentParser();p.add_argument("signature");p.add_argument("--rpc-url",default=os.getenv("SOLANA_RPC_URL","https://api.mainnet-beta.solana.com"));a=p.parse_args();body=json.dumps({"jsonrpc":"2.0","id":1,"method":"getTransaction","params":[a.signature,{"encoding":"jsonParsed","maxSupportedTransactionVersion":0}]}).encode();r=urllib.request.Request(a.rpc_url,data=body,headers={"Content-Type":"application/json"});print(json.dumps(summarize(json.load(urllib.request.urlopen(r))["result"]),indent=2))
if __name__=="__main__":main()
