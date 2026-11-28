import requests
from dotenv import load_dotenv, find_dotenv
import json
import os
import time
import hmac
import hashlib


dotenv_path = find_dotenv()
load_dotenv(dotenv_path)
API_KEY_BUY = os.getenv("ACCESS_KEY_BUY")
API_SECRET_BUY = os.getenv("SECRET_KEY_BUY")

SOLANA_ADDRESS = os.getenv("SOLANA_ADDRESS")
ERC20_ADDRESS = os.getenv("ERC20_ADDRESS")


def get_token_balance(token_name, tries = 0):
    if tries == 3:
        return 0
    try:
        url = 'https://api.mexc.com/api/v3/account'
        timestamp = str(int(time.time() * 1000))
        query_string = f"timestamp={timestamp}"
        signature = hmac.new(
            API_SECRET_BUY.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        final_url = f"{url}?{query_string}&signature={signature}"
        headers = {
            'X-MEXC-APIKEY': API_KEY_BUY
        }
        response = requests.get(final_url, headers=headers)
        data =  response.json()
        
        balances = data['balances']
        for balance in balances:
            if balance['asset'] == token_name:
                if balance['locked'] != 0:
                    return float(balance['free'])
                else:
                    return "FROZEN_BALANCE"
                
        return 0
                
    except Exception as e:
        print(f"Error fetching data for {token_name}: {e} in get_token_balance()")
        time.sleep(1.2)
        return get_token_balance(token_name, tries + 1)
            
    

def withdraw(token_name, amount, chain, tries = 0):
    if tries == 3:
        return {'msg': 'Error withdrawing funds'}
    #Chain check
    if chain == "Solana":
        network = "SOL"
        withdraw_address = SOLANA_ADDRESS
    elif chain == "Ethereum":
        network = "ETH"
        withdraw_address = ERC20_ADDRESS
    elif chain == "Binance Smart Chain":
        network = "BSC"
        withdraw_address = ERC20_ADDRESS
    elif chain == "Base":
        network = "BASE"
        withdraw_address = ERC20_ADDRESS
        
    
    url = 'https://api.mexc.com/api/v3/capital/withdraw'
    timestamp = str(int(time.time() * 1000))
    query_string = f'coin={token_name}&netWork={network}&address={withdraw_address}&amount={amount}&timestamp={timestamp}'
    signature = hmac.new(
        API_SECRET_BUY.encode("utf-8"),
        query_string.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    final_url = f'{url}?{query_string}&signature={signature}'
    headers = {
    'X-MEXC-APIKEY': API_KEY_BUY
    }
    try:
        response = requests.post(final_url, headers=headers)
        data =  response.json()
        if 'code' in data:
            return {'msg': data['msg']}
        else:
            return {'id': data['id']}
    except Exception as e:
        print(f"Error fetching data for {token_name}: {e} in withdraw()")
        time.sleep(1.2)
        return withdraw(token_name, amount, chain, tries + 1)
        


def full_withdraw(token_name, chain):
    balance = get_token_balance(token_name)
    #Checking for error codes
    if balance == 0:
        return {'msg': 'Error fething balance'}
    elif balance == "FROZEN_BALANCE":
        return {'msg': 'There is a frozen balance'}
    
    withdraw_info = withdraw(token_name, balance, chain)
    return withdraw_info


def cancel_withdraw(withdraw_id, tries = 0):
    if tries == 3:
        return {'msg': 'Error canceling withdrawal'}
    url = 'https://api.mexc.com/api/v3/capital/withdraw'
    timestamp = str(int(time.time() * 1000))
    query_string = f"id={withdraw_id}&timestamp={timestamp}"
    signature = hmac.new(
        API_SECRET_BUY.encode("utf-8"),
        query_string.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    final_url = f'{url}?{query_string}&signature={signature}'
    headers = {
    'X-MEXC-APIKEY': API_KEY_BUY
    }
    try:
        response = requests.delete(final_url, headers=headers)
        if "id" in response.json():
            return {'success': True}
    except Exception as e:
        time.sleep(1.2)
        return cancel_withdraw(withdraw_id, tries + 1)
    


