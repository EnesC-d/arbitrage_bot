import requests
import json
import time
import os
from dotenv import load_dotenv, find_dotenv
import sys
from datetime import datetime, timezone
import base64
import hmac
import hashlib
import urllib.parse

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)
JUP_API_KEY = os.getenv("API_KEY_JUP")

USDT_MINT = 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB'
USDT_BSC_MINT = '0x55d398326f99059ff775485246999027b3197955'
USDC_MINT = '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913'
USDT_ETH_MINT = "0xdac17f958d2ee523a2206206994597c13d831ec7"


def get_ultra_quote(input_amount, input_mint, token_decimal, instruction):
    try:
        url = "https://api.jup.ag/ultra/v1/order"
        headers = {
            'Content-Type': 'application/json',
            'x-api-key': JUP_API_KEY
        }
        if instruction == 'buy':
            params = {
                "inputMint": input_mint,
                "outputMint": USDT_MINT,
                "amount": round(input_amount * 10**token_decimal),
                "slippageBps": 50  # Slippage in basis points (0.5%)
            }
        elif instruction == 'sell':
            params = {
                "inputMint": USDT_MINT,
                "outputMint": input_mint,
                "amount": round(input_amount * 10**6),
                "slippageBps": 50  # Slippage in basis points (0.5%)
            }
        
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status()
        
        data = response.json()
        if instruction == 'buy':
            print(f"Tokens out on Jupiter: {float(data['outAmount'])/(10**6)}")
            return float(data['outAmount'])/(10**6)
        elif instruction == 'sell':
            print(f"Tokens out on Jupiter: {float(data['outAmount'])/(10**token_decimal)}")
            return float(data['outAmount'])/(10**token_decimal)
        
    except requests.exceptions.HTTPError as e:
        if response.status_code == 429:
            print("Error: Too Many Requests. You have exceeded the rate limit.")
            time.sleep(10)
        else:
            print(f"HTTP Error: {e}")
            print(f"Error info: {response.text}")
        return 0


def get_amount_out(input_amount, input_mint, token_decimal, instruction): #Simulation for swap on Jupiter!! If instruction==buy amount in USDT !! If instruction==sell amount of Tokens
    if instruction == 'buy':
        # Jupiter Swap API endpoint for quote
        url = "https://lite-api.jup.ag/swap/v1/quote"
        
        # Parameters for the API request
        params = {
            "inputMint": input_mint,
            "outputMint": USDT_MINT,
            "amount": round(input_amount * 10**token_decimal),
            "slippageBps": 50  # Slippage in basis points (0.5%)
        }
        
        try:
            # Make a GET request to the Jupiter Swap API
            response = requests.get(url, params=params)
            
            if response.status_code == 400:
                data = response.json()
                if data.get("errorCode") == "COULD_NOT_FIND_ANY_ROUTE":
                    #print('No route') #!!!!!!!!!!!!!
                    return 0  # Return 0 silently for this specific error
                elif data.get("errorCode") == "TOKEN_NOT_TRADABLE":
                    #print('Token Not tradeble') #!!!!!!!!
                    return 0
                
            response.raise_for_status()  # Raise an error for bad status codes
            
            # Parse the JSON response
            data = response.json()
            
            # Extract the amount out from the response
            amount_out = data.get('outAmount', 0)
            #print("🟢🟢 Buying amount {}".format(float(amount_out)/(10**6))) #!!!!!!!!!
            
            return float(amount_out)/(10**6)
        
        except requests.exceptions.HTTPError as e:
            # Handle 429 Too Many Requests error
            if response.status_code == 429:
                #print("Error: Too Many Requests. You have exceeded the rate limit.")
                
                #time_last_used_jup = time.time()
                
                #jupiter_status = False
                #return get_amount_out_alternative(input_amount, input_mint, token_decimal, instruction)
                
                sys.exit()
                
                
            else:
                print(f"HTTP Error: {e}")
            return None
    elif instruction == 'sell':
        # Jupiter Swap API endpoint for quote
        url = "https://lite-api.jup.ag/swap/v1/quote"
        
        # Parameters for the API request
        params = {
            "inputMint": USDT_MINT,
            "outputMint": input_mint,
            "amount": round(input_amount * 10**6),
            "slippageBps": 50  # Slippage in basis points (0.5%)
        }
        
        try:
            # Make a GET request to the Jupiter Swap API
            response = requests.get(url, params=params)
            
            if response.status_code == 400:
                data = response.json()
                if data.get("errorCode") == "COULD_NOT_FIND_ANY_ROUTE":
                    return 0  # Return 0 silently for this specific error
                elif data.get("errorCode") == "TOKEN_NOT_TRADABLE":
                    return 0
                
            response.raise_for_status()  # Raise an error for bad status codes
            
            # Parse the JSON response
            data = response.json()
            
            # Extract the amount out from the response
            amount_out = data.get('outAmount', 0)
            
            return float(amount_out)/(10**token_decimal)
        
        except requests.exceptions.HTTPError as e:
            # Handle 429 Too Many Requests error
            if response.status_code == 429:
                #print("Error: Too Many Requests. You have exceeded the rate limit.")
                
                #time_last_used_jup = time.time()
                
                #jupiter_status = False
                #return get_amount_out_alternative(input_amount, input_mint, token_decimal, instruction)
                
                sys.exit()
                
            else:
                print(f"HTTP Error: {e}")
            return None
            
        
        except requests.exceptions.RequestException as e:
            print(f"Error fetching data from Jupiter Swap API: {e}")
            return None


def get_okx_output1(input_amount, input_mint, token_decimal, instruction, token_chain):
    if token_chain == "BSC":
        chain_id = "56"
        USD = USDT_BSC_MINT
        stable_decimal = 18
    elif token_chain == "BASE":
        chain_id = "8453"
        USD = USDC_MINT
        stable_decimal = 6
    elif token_chain == "ETH":
        chain_id = "1"
        USD = USDT_ETH_MINT
        stable_decimal = 6
        
    try:
        # Configuration
        API_KEY = os.getenv("OKX_QUOTE_1_API_KEY")
        SECRET = os.getenv("OKX_QUOTE_1_SECRET")
        PASSPHRASE = os.getenv("OKX_QUOTE_1_PASSPHRASE")
        PROJECT_ID = os.getenv("OKX_QUOTE_1_PROJECT_ID")

        # Request parameters
        if instruction == 'buy':
            params = {
            "amount": str(round(input_amount * 10**token_decimal)),
            "chainIndex": chain_id, # Chain ID for Solana
            "fromTokenAddress": input_mint,
            "toTokenAddress": USD,
            "feePercent": "0.01",
            "swapMode": "exactIn"
            
            }
        elif instruction == 'sell':
            params = {
            "amount": str(round(input_amount * 10**stable_decimal)),
            "chainIndex": chain_id, # Chain ID for Solana
            "fromTokenAddress": USD,
            "toTokenAddress": input_mint,
            "feePercent": "0.01",
            "swapMode": "exactIn"
            }

        def get_okx_timestamp():
            """Generate ISO 8601 timestamp with milliseconds"""
            return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

        def generate_signature(timestamp, secret, method, path, body=""):
            """Generate OKX-compatible HMAC SHA256 signature"""
            message = timestamp + method.upper() + path + body
            signature = hmac.new(
                bytes(secret, 'utf-8'),
                bytes(message, 'utf-8'),
                hashlib.sha256
            ).digest()
            return base64.b64encode(signature).decode()

        # Prepare request
        timestamp = get_okx_timestamp()
        method = "GET"
        path = "/api/v6/dex/aggregator/quote"
        query_string = urllib.parse.urlencode(params)
        full_path = path + "?" + query_string

        # Generate signature using full path with query string
        signature = generate_signature(timestamp, SECRET, method, full_path)

        # Headers
        headers = {
            "OK-ACCESS-PROJECT": PROJECT_ID,
            "OK-ACCESS-KEY": API_KEY,
            "OK-ACCESS-SIGN": signature,
            "OK-ACCESS-PASSPHRASE": PASSPHRASE,
            "OK-ACCESS-TIMESTAMP": timestamp,
            "Content-Type": "application/json"
        }

        # Make the request
        response = requests.get(
            "https://www.okx.com" + path,
            params=params,
            headers=headers
        )

        data= response.json()
        if instruction == 'buy':
            print(f"Tokens out on OKX: {float(data['data'][0]['toTokenAmount'])/(10**stable_decimal)}")
            print(f"Tokens in {input_amount}, with address {input_mint} on buying")
            return float(data['data'][0]['toTokenAmount'])/(10**stable_decimal)
        elif instruction == 'sell':
            print(f"Tokens out on OKX: {float(data['data'][0]['toTokenAmount'])/(10**token_decimal)}")
            print(f"Tokens in {input_amount}, with address {input_mint} on selling")
            return float(data['data'][0]['toTokenAmount'])/(10**token_decimal)
        
    except Exception as e:
        print(f"Error fetching data from OKX: {e}")
        print(f"Response: {response.text}")
        return 0


def get_okx_output2(input_amount, input_mint, token_decimal, instruction, token_chain):
    if token_chain == "BSC":
        chain_id = "56"
        USD = USDT_BSC_MINT
        stable_decimal = 18
    elif token_chain == "BASE":
        chain_id = "8453"
        USD = USDC_MINT
        stable_decimal = 6
    elif token_chain == "ETH":
        chain_id = "1"
        USD = USDT_ETH_MINT
        stable_decimal = 6
        
    try:
        # Configuration
        API_KEY = os.getenv("OKX_QUOTE_2_API_KEY")
        SECRET = os.getenv("OKX_QUOTE_2_SECRET")
        PASSPHRASE = os.getenv("OKX_QUOTE_2_PASSPHRASE")
        PROJECT_ID = os.getenv("OKX_QUOTE_2_PROJECT_ID")

        # Request parameters
        if instruction == 'buy':
            params = {
            "amount": str(round(input_amount * 10**token_decimal)),
            "chainIndex": chain_id, # Chain ID for Solana
            "fromTokenAddress": input_mint,
            "toTokenAddress": USD,
            "feePercent": "0.01",
            "swapMode": "exactIn"
            
            }
        elif instruction == 'sell':
            params = {
            "amount": str(round(input_amount * 10**stable_decimal)),
            "chainIndex": chain_id, # Chain ID for Solana
            "fromTokenAddress": USD,
            "toTokenAddress": input_mint,
            "feePercent": "0.01",
            "swapMode": "exactIn"  
            
            }

        def get_okx_timestamp():
            """Generate ISO 8601 timestamp with milliseconds"""
            return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

        def generate_signature(timestamp, secret, method, path, body=""):
            """Generate OKX-compatible HMAC SHA256 signature"""
            message = timestamp + method.upper() + path + body
            signature = hmac.new(
                bytes(secret, 'utf-8'),
                bytes(message, 'utf-8'),
                hashlib.sha256
            ).digest()
            return base64.b64encode(signature).decode()

        # Prepare request
        timestamp = get_okx_timestamp()
        method = "GET"
        path = "/api/v6/dex/aggregator/quote"
        query_string = urllib.parse.urlencode(params)
        full_path = path + "?" + query_string

        # Generate signature using full path with query string
        signature = generate_signature(timestamp, SECRET, method, full_path)

        # Headers
        headers = {
            "OK-ACCESS-PROJECT": PROJECT_ID,
            "OK-ACCESS-KEY": API_KEY,
            "OK-ACCESS-SIGN": signature,
            "OK-ACCESS-PASSPHRASE": PASSPHRASE,
            "OK-ACCESS-TIMESTAMP": timestamp,
            "Content-Type": "application/json"
        }

        # Make the request
        response = requests.get(
            "https://www.okx.com" + path,
            params=params,
            headers=headers
        )

        data= response.json()
        if instruction == 'buy':
            print(f"Tokens out on OKX: {float(data['data'][0]['toTokenAmount'])/(10**stable_decimal)}")
            print(f"Tokens in {input_amount}, with address {input_mint} on buying")
            return float(data['data'][0]['toTokenAmount'])/(10**stable_decimal)
        elif instruction == 'sell':
            print(f"Tokens out on OKX: {float(data['data'][0]['toTokenAmount'])/(10**token_decimal)}")
            print(f"Tokens in {input_amount}, with address {input_mint} on selling")
            return float(data['data'][0]['toTokenAmount'])/(10**token_decimal)
        
    except Exception as e:
        print(f"Error fetching data from OKX: {e}")
        print(f"Response: {response.text}")
        return 0


def get_okx_output3(input_amount, input_mint, token_decimal, instruction, token_chain):
    if token_chain == "BSC":
        chain_id = "56"
        USD = USDT_BSC_MINT
        stable_decimal = 18
    elif token_chain == "BASE":
        chain_id = "8453"
        USD = USDC_MINT
        stable_decimal = 6
    elif token_chain == "ETH":
        chain_id = "1"
        USD = USDT_ETH_MINT
        stable_decimal = 6
        
    try:
        # Configuration
        API_KEY = os.getenv("OKX_QUOTE_3_API_KEY")
        SECRET = os.getenv("OKX_QUOTE_3_SECRET")
        PASSPHRASE = os.getenv("OKX_QUOTE_3_PASSPHRASE")
        PROJECT_ID = os.getenv("OKX_QUOTE_3_PROJECT_ID")

        # Request parameters
        if instruction == 'buy':
            params = {
            "amount": str(round(input_amount * 10**token_decimal)),
            "chainIndex": chain_id, # Chain ID for Solana
            "fromTokenAddress": input_mint,
            "toTokenAddress": USD,
            "feePercent": "0.01",
            "swapMode": "exactIn" 
            
            }
        elif instruction == 'sell':
            params = {
            "amount": str(round(input_amount * 10**stable_decimal)),
            "chainIndex": chain_id, # Chain ID for Solana
            "fromTokenAddress": USD,
            "toTokenAddress": input_mint,
            "feePercent": "0.01",
            "swapMode": "exactIn"
            
            }

        def get_okx_timestamp():
            """Generate ISO 8601 timestamp with milliseconds"""
            return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

        def generate_signature(timestamp, secret, method, path, body=""):
            """Generate OKX-compatible HMAC SHA256 signature"""
            message = timestamp + method.upper() + path + body
            signature = hmac.new(
                bytes(secret, 'utf-8'),
                bytes(message, 'utf-8'),
                hashlib.sha256
            ).digest()
            return base64.b64encode(signature).decode()

        # Prepare request
        timestamp = get_okx_timestamp()
        method = "GET"
        path = "/api/v6/dex/aggregator/quote"
        query_string = urllib.parse.urlencode(params)
        full_path = path + "?" + query_string

        # Generate signature using full path with query string
        signature = generate_signature(timestamp, SECRET, method, full_path)

        # Headers
        headers = {
            "OK-ACCESS-PROJECT": PROJECT_ID,
            "OK-ACCESS-KEY": API_KEY,
            "OK-ACCESS-SIGN": signature,
            "OK-ACCESS-PASSPHRASE": PASSPHRASE,
            "OK-ACCESS-TIMESTAMP": timestamp,
            "Content-Type": "application/json"
        }

        # Make the request
        response = requests.get(
            "https://www.okx.com" + path,
            params=params,
            headers=headers
        )

        data= response.json()
        if instruction == 'buy':
            print(f"Tokens out on OKX: {float(data['data'][0]['toTokenAmount'])/(10**stable_decimal)}")
            print(f"Tokens in {input_amount}, with address {input_mint} on buying")
            return float(data['data'][0]['toTokenAmount'])/(10**stable_decimal)
        elif instruction == 'sell':
            print(f"Tokens out on OKX: {float(data['data'][0]['toTokenAmount'])/(10**token_decimal)}")
            print(f"Tokens in {input_amount}, with address {input_mint} on selling")
            return float(data['data'][0]['toTokenAmount'])/(10**token_decimal)
        
    except Exception as e:
        print(f"Error fetching data from OKX: {e}")
        print(f"Response: {response.text}")
        return 0
    
    
def get_okx_output4(input_amount, input_mint, token_decimal, instruction, token_chain):
    if token_chain == "BSC":
        chain_id = "56"
        USD = USDT_BSC_MINT
        stable_decimal = 18
    elif token_chain == "BASE":
        chain_id = "8453"
        USD = USDC_MINT
        stable_decimal = 6
    elif token_chain == "ETH":
        chain_id = "1"
        USD = USDT_ETH_MINT
        stable_decimal = 6
        
    try:
        # Configuration
        API_KEY = os.getenv("OKX_QUOTE_4_API_KEY")
        SECRET = os.getenv("OKX_QUOTE_4_SECRET")
        PASSPHRASE = os.getenv("OKX_QUOTE_4_PASSPHRASE")
        PROJECT_ID = os.getenv("OKX_QUOTE_4_PROJECT_ID")

        # Request parameters
        if instruction == 'buy':
            params = {
            "amount": str(round(input_amount * 10**token_decimal)),
            "chainIndex": chain_id, # Chain ID for Solana
            "fromTokenAddress": input_mint,
            "toTokenAddress": USD,
            "feePercent": "0.01",
            "swapMode": "exactIn"
            
            }
        elif instruction == 'sell':
            params = {
            "amount": str(round(input_amount * 10**stable_decimal)),
            "chainIndex": chain_id, # Chain ID for Solana
            "fromTokenAddress": USD,
            "toTokenAddress": input_mint,
            "feePercent": "0.01",
            "swapMode": "exactIn"
            
            }

        def get_okx_timestamp():
            """Generate ISO 8601 timestamp with milliseconds"""
            return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

        def generate_signature(timestamp, secret, method, path, body=""):
            """Generate OKX-compatible HMAC SHA256 signature"""
            message = timestamp + method.upper() + path + body
            signature = hmac.new(
                bytes(secret, 'utf-8'),
                bytes(message, 'utf-8'),
                hashlib.sha256
            ).digest()
            return base64.b64encode(signature).decode()

        # Prepare request
        timestamp = get_okx_timestamp()
        method = "GET"
        path = "/api/v6/dex/aggregator/quote"
        query_string = urllib.parse.urlencode(params)
        full_path = path + "?" + query_string

        # Generate signature using full path with query string
        signature = generate_signature(timestamp, SECRET, method, full_path)

        # Headers
        headers = {
            "OK-ACCESS-PROJECT": PROJECT_ID,
            "OK-ACCESS-KEY": API_KEY,
            "OK-ACCESS-SIGN": signature,
            "OK-ACCESS-PASSPHRASE": PASSPHRASE,
            "OK-ACCESS-TIMESTAMP": timestamp,
            "Content-Type": "application/json"
        }

        # Make the request
        response = requests.get(
            "https://www.okx.com" + path,
            params=params,
            headers=headers
        )

        data= response.json()
        if instruction == 'buy':
            print(f"Tokens out on OKX: {float(data['data'][0]['toTokenAmount'])/(10**stable_decimal)}")
            print(f"Tokens in {input_amount}, with address {input_mint} on buying")
            return float(data['data'][0]['toTokenAmount'])/(10**stable_decimal)
        elif instruction == 'sell':
            print(f"Tokens out on OKX: {float(data['data'][0]['toTokenAmount'])/(10**token_decimal)}")
            print(f"Tokens in {input_amount}, with address {input_mint} on selling")
            return float(data['data'][0]['toTokenAmount'])/(10**token_decimal)
        
    except Exception as e:
        print(f"Error fetching data from OKX: {e}")
        print(f"Response: {response.text}")
        return 0
    
