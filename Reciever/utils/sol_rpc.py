import requests
import json
import time
import os
from dotenv import load_dotenv, find_dotenv

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)

WALLET = os.getenv("SOLANA_ADDRESS")



def wait_for_token_arrival(token_address, wss_rpc_url, stop_event):
    time.sleep(45)
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTokenAccountsByOwner",
        "params": [
            WALLET,
            {"mint": token_address},
            {"encoding": "jsonParsed"}
        ]
    }
    start_time = time.time()
    while True:
        if stop_event.is_set() or time.time() - start_time > 1800:
            break
        
        response = requests.post(wss_rpc_url, json=payload)
        data = response.json()
        
        
        data = response.json()
        if data['result']['value'] != []:
            if data['result']['value'][0]["account"]["data"]["parsed"]["info"]["tokenAmount"]["amount"] != "0":
                break
            
        time.sleep(3)