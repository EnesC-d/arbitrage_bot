import requests
import time
import hmac
import urllib.parse
import json
import hashlib
from colorama import Fore, Back, Style, init
import asyncio
import websockets
import mexc_proto.PushDataV3ApiWrapper_pb2 as PushDataV3ApiWrapper_pb2
from google.protobuf.json_format import MessageToDict
import os
from dotenv import find_dotenv, load_dotenv

init(autoreset=True)

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)

API_KEY = os.getenv("READING_API_KEY")
API_SECRET = os.getenv("READING_SECRET_KEY")
MORALIS_API = os.getenv("MORALIS_API_KEY")



def get_token_decimals(token_address):
    url = "https://deep-index.moralis.io/api/v2.2/erc20/metadata?chain=base&addresses={}".format(token_address)

    headers = {
    "Accept": "application/json",
    "X-API-Key": MORALIS_API
    }
    
    try:

        response = requests.request("GET", url, headers=headers)

        data = response.json()
        
        if 'message' in data[0]:
            if data[0]['message'] == 'Internal server error occurred, please try again later':
                data = 'stop'
                return data
        
        return data[0]['decimals']
    except Exception as e:
        print(f"Error: {e}")
        print(f"Response: {response.text}")
        return 'stop'


def parse_depth_message(binary_data: bytes):
    """
    Decompress & decode a MEXC Protobuf depth message to Python dict
    """
    # Step 2: Decode using PushDataV3ApiWrapper
    wrapper = PushDataV3ApiWrapper_pb2.PushDataV3ApiWrapper()
    wrapper.ParseFromString(binary_data)
    
    # Convert protobuf to Python dict
    data_dict = MessageToDict(wrapper, preserving_proto_field_name=True)
    return data_dict


def fetching_mexc_orderbook(tokensName):
    #Hardcoded tokens to avoid
    subscriptions = []
    token_tries = {}
    tokens_return_data = {}
    for tokenName in tokensName:
        msg_param = f"spot@public.limit.depth.v3.api.pb@{tokenName}USDT@5"
        subscriptions.append(msg_param)
    async def subscribe_orderbook():
        # Updated WebSocket URL (confirmed working as of April 2024)
        uri = "wss://wbs-api.mexc.com/ws"
        
        async with websockets.connect(uri) as ws:
            # Correct subscription format for MEXC
            
            subscribe_message = {
                "method": "SUBSCRIPTION",  # Required field
                "params": subscriptions  # Required field
            }
            await ws.send(str(subscribe_message).replace("'", '"'))
            #print("Successfully subscribed to BTC/USDT order book. Waiting for updates...")
            itterations = 0
            while True:
                try:
                    itterations += 1
                    message = await ws.recv()
                    
                    if isinstance(message, str):
                        # Handle JSON heartbeats/pings
                        continue
                        
                    orderbook_data = parse_depth_message(message)
                    if 'publicLimitDepths' in orderbook_data:
                        if orderbook_data['symbol'] not in tokens_return_data:
                            tokens_return_data[orderbook_data['symbol']] = orderbook_data
                    
                    
                    
                    if itterations == 25:
                        return tokens_return_data
                
                    
                except Exception as e:
                    print(f"Error: {e}")
                    return "No data"
                
    temp_dict = asyncio.run(subscribe_orderbook())
    final_dict = {}
    for token in tokensName:
        if token+"USDT" in temp_dict:
            final_dict[token] = temp_dict[token+"USDT"]
        else:
            final_dict[token] = "NO_DATA"
    
    return final_dict

def check_deposit_and_withdraw(tokenData, tokenName):
    if tokenData['networkList'][0]['depositEnable'] == True and tokenData['networkList'][0]['withdrawEnable'] == True:
        return True
    else:
        return False


def scraping_tokens():
    
    url = "https://api.mexc.com/api/v3/capital/config/getall"
    
    # Generate timestamp
    timestamp = str(int(time.time() * 1000))

    # Create the signature
    query_string = f"timestamp={timestamp}"
    signature = hmac.new(API_SECRET.encode(), query_string.encode(), hashlib.sha256).hexdigest()
    
    # Final request URL with signature
    request_url = f"{url}?{query_string}&signature={signature}"

    # Headers with API key
    headers = {
        "X-MEXC-APIKEY": API_KEY
    }
    
    try:
        
        response = requests.get(request_url, headers=headers)
        
        response.raise_for_status()
        data = response.json()
        print("Tokens fetched successfully.")
        bad_tokens = []
        sets_list = []
        set_list = []
        tmp_counter = 0 #Counter to have limit up to 19 tokens
        #Prepare tokens for scraping on mexc
        dict_for_address = {}
        all_tokens = []
        for token in data:
            if len(token['networkList']) < 2:
                if token['networkList'][0]['network'] == "BASE" and token['coin'] != "ETH" and check_deposit_and_withdraw(token, token['coin']) == True:
                    if tmp_counter != 19:
                        all_tokens.append(token['coin'])
                        set_list.append(token['coin'])
                        tmp_counter += 1
                        dict_for_address[token['coin']] = token['networkList'][0]['contract']
                    else:
                        sets_list.append(set_list)
                        set_list = []
                        tmp_counter = 0
        
        if len(set_list) != 0:
            sets_list.append(set_list)
            
        
        #Get if data is recieved from MEXC
        final_dict = {}
        print("Getting Orderbook data from MEXC")
        for token_set in sets_list:
            #Prepare tokens for scraping
            print("Getting Orderbook for tokens: ", token_set)
            temp_dict = fetching_mexc_orderbook(token_set)
            for token in temp_dict:
                final_dict[token] = temp_dict[token]
        
        list_of_ready_tokens = []
        print("Getting decimal for tokens")
        for token in all_tokens:
            if token not in final_dict:
                print("TOKEN NOT CHECKED: ", token)
        for token in final_dict:
            if final_dict[token] == "NO_DATA":
                print("Token not found: ", token)
                bad_tokens.append(token)
            else:
                print(f"Getting decimal for {token}")
                decimal = get_token_decimals(dict_for_address[token])
                if decimal == 'stop':
                    print("Token is not written because of decimal")
                    bad_tokens.append(token)
                else:
                    list_of_ready_tokens.append([token, dict_for_address[token], decimal])
                    
        bad_tokens.append(len(bad_tokens))
        with open('bad_tokens.json', 'w') as f:
            json.dump(bad_tokens, f, indent=4)
        
        
        with open('tokens_info.txt', 'r', encoding='utf-8') as f:
            bsc_tokens = []
            lines = f.readlines()
            for line in lines:
                bsc_tokens.append(line.split())
        
        
        with open('tokens_info.txt', 'w', encoding='utf-8') as f: 
            for item in bsc_tokens:
                f.write(f"{item[0]} {item[1]} {item[2]} {item[3]}\n")
            for item in list_of_ready_tokens:
                f.write(f"{item[0]} {item[1]} {item[2]} BASE\n")
        print(f"{Fore.GREEN}Data is written SUCCESSFULLY!! {Style.RESET_ALL}")
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data: {e}")
        
        
scraping_tokens()