import requests
import json
import hashlib
import hmac
import urllib.parse
import time
import webbrowser
import pyperclip
import sys
import tkinter as tk
from screeninfo import get_monitors
from pathlib import Path
import os
from dotenv import find_dotenv, load_dotenv
from urllib.parse import quote
from urllib.parse import urlencode
from datetime import datetime, timezone
import base64
from google.cloud import pubsub_v1
import utils.quotes as quotes
import zmq

current_file_path = os.path.abspath(__file__)
current_directory = os.path.dirname(current_file_path)

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)

#GOOGLE CLOUD (PUB/SUB)
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")
cred_path = os.path.join(current_directory, os.getenv("GCP_CREDENTIALS_PATH"))
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = cred_path

publisher = pubsub_v1.PublisherClient()
topic_path = f'projects/{GCP_PROJECT_ID}/topics/swap-instructions'

subscriber_executed = pubsub_v1.SubscriberClient()
sub_exec_path = f'projects/{GCP_PROJECT_ID}/subscriptions/exec-eth'

#API KEYS FOR TRADING
API_KEY_BUY = os.getenv("ACCESS_KEY_BUY")
API_SECRET_BUY = os.getenv("SECRET_KEY_BUY")

#API KEY FOR MEXC
API_KEY = os.getenv("READING_API_KEY")
API_SECRET = os.getenv("READING_SECRET_KEY")



#Basic USD CONSTANTS
USDT_MINT = '0x55d398326f99059ff775485246999027b3197955'
USDC_MINT = '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913'
USDT_ETH_MINT = "0xdac17f958d2ee523a2206206994597c13d831ec7"

global program_runs
program_runs = 0

quote_usage = {"okx1": 0, "okx2": 0}

paused_tokens = {}

is_remote = False


def remote_tinker():
    is_remote_result = None
    root = tk.Tk()
    
    def on_button_click_no():
        nonlocal is_remote_result
        is_remote_result = False
        root.destroy()  # Close the window when the button is clicked
        
    def on_button_click_yes():
        nonlocal is_remote_result
        is_remote_result = True
        root.destroy()  # Close the window when the button is clicked
        
        
    root.geometry("500x500")
    root.configure(bg="black")
    
    label1 = tk.Label(root, text="REMOTE PROGRAM?", font=('Arial', 20), fg='white', bg='black', wraplength=200, justify="center")
    button_yes = tk.Button(root, text="Yes", command=on_button_click_yes, width = 40, height=4, bg='green')
    button_no = tk.Button(root, text="No", command=on_button_click_no, width = 40, height=4, bg='red')
    label1.pack(pady=(10,10))
    button_yes.pack(pady=(10,10))
    button_no.pack(pady=(10,10))
    
    root.mainloop()
    
    return is_remote_result

    
is_remote = remote_tinker()   

if is_remote == False:
    ZMQ_SEND_STRING = os.getenv("ETH_MAIN_ZMQ_SENDER")
    context = zmq.Context()
    socket = context.socket(zmq.REQ)
    socket.connect(ZMQ_SEND_STRING)



def get_amount_out(input_amount, input_mint, token_decimal, instruction): #Simulation for swap on Jupiter!! If instruction==buy amount in USDT !! If instruction==sell amount of Tokens
    cur_time = time.time()
    if cur_time - quote_usage['okx1'] > 1.1:
        quote_usage['okx1'] = cur_time
        return quotes.get_okx_output3(input_amount, input_mint, token_decimal, instruction, token_chain)
    elif cur_time - quote_usage['okx2'] > 1.1:
        quote_usage['okx2'] = cur_time
        return quotes.get_okx_output4(input_amount, input_mint, token_decimal, instruction, token_chain)

    else:
        lst_of_times = [quote_usage['okx1'], quote_usage['okx2']]
        min_time = min(lst_of_times)
        time_to_wait = min_time + 1.1 - cur_time
        time.sleep(time_to_wait)
        return get_amount_out(input_amount, input_mint, token_decimal, instruction)


def fetching_witdraw_fee(token): #Return Float value of the withdraw fee for the token
    with open('withdrawal_info.json', 'r') as f:
        data = json.load(f)
    for asset in data:
        if asset['coin'] == token:
            return (float(asset['networkList'][0]['withdrawFee']), asset['networkList'][0]['withdrawEnable'])


def write_invested_profit_trade_info(usdt_in, usdt_out, token_name, token_address): #Writing to JSON file informations about profit and invested amount**************
    current_datetime = time.strftime("%Y-%m-%d_%H-%M-%S")  # use safe format (no colons)
    filename = f"{token_name}_{current_datetime}.json"
    
    with open(f'executed_trades/{filename}', 'w') as f:
        json.dump({
            "usdt_investered": usdt_in,
            "usdt_got": usdt_out,
            "token_name": token_name,
            "token_address": token_address
        } , f, indent=4)


def get_wihdraw_info_file(tokens): #Void function for creating withdrawal_info.json file with withdraw FEE informations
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
        temp_list = []
        for asset in data:
                temp_list.append( {
                    'coin': asset['coin'],
                    'networkList': [
                        {
                            'network': network['network'],
                            'withdrawFee': network['withdrawFee'],
                            'minWithdrawAmount': network['withdrawMin'],
                            'withdrawEnable': network['withdrawEnable'],
                            'depositEnable' : network['depositEnable'],
                            'withdrawTips': network['withdrawTips']
                        } for network in asset['networkList']
                    ]
                })
        lst = []
        for token in tokens:
            for asset in temp_list:
                if asset['coin'] == token[0]:
                    lst.append(asset)

        with open('withdrawal_info.json', 'w') as json_file:
            json.dump(lst, json_file, indent=4)
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data for withdraw info: {e}")


def price_compare(mexc_order_book, solana_price): #FOR BUYING ON MEXC!! Returns "No arbitrage opportunity" or (avg_price, sum_usdt, num_of_tokens, mexc_list)
    #print(mexc_order_book)
    if mexc_order_book['asks'] == []:
        return "No arbitrage opportunity"
    
    if float(mexc_order_book['asks'][0][0]) < float(solana_price[0]):
        mexc_list = []
        sum_usdt = 0
        num_of_tokens = 0
        counter = 0
        while float(mexc_order_book['asks'][counter][0]) < float(solana_price[0]):
            sum_usdt += float(mexc_order_book['asks'][counter][0]) * float(mexc_order_book['asks'][counter][1])
            num_of_tokens += float(mexc_order_book['asks'][counter][1])
            avg_price = sum_usdt / num_of_tokens
            mexc_list.append([mexc_order_book['asks'][counter], sum_usdt])
            counter += 1
            
            if sum_usdt > 150:
                sum_usdt = 150
                num_of_tokens = sum_usdt / avg_price
                break
            
            if counter == 9:
                break
        
        #print('Buying Orders MEXC: {}'.format(mexc_list)) #!!!!!
        avg_price = sum_usdt / num_of_tokens
        return (avg_price, sum_usdt, num_of_tokens, mexc_list)
    else:
        return "No arbitrage opportunity"


def price_compare_sell(mexc_order_book, solana_price): #FOR SELLING ON MEXC!! Returns "No arbitrage opportunity" or (avg_price, sum_usdt, num_of_tokens, mexc_list)
    if mexc_order_book['bids'] == []:
        return "No arbitrage opportunity"
    
    if float(mexc_order_book['bids'][0][0]) > float(solana_price[0]):
        mexc_list = []
        sum_usdt = 0
        num_of_tokens = 0
        counter = 0
        while float(mexc_order_book['bids'][counter][0]) > float(solana_price[0]):
            sum_usdt += float(mexc_order_book['bids'][counter][0]) * float(mexc_order_book['bids'][counter][1])
            num_of_tokens += float(mexc_order_book['bids'][counter][1])
            avg_price = sum_usdt / num_of_tokens
            mexc_list.append([mexc_order_book['bids'][counter], sum_usdt])
            counter += 1
            
            if sum_usdt > 150:
                sum_usdt = 150
                num_of_tokens = sum_usdt / avg_price
                break
            
            if counter == 18 or len(mexc_order_book['bids']) - 1 == counter:
                break
        #print(mexc_list)
        avg_price = sum_usdt / num_of_tokens
        sum_usdt = sum_usdt - sum_usdt*0.1
        num_of_tokens = num_of_tokens - num_of_tokens*0.1
        
        return (avg_price, sum_usdt, num_of_tokens, mexc_list)
    else:
        return "No arbitrage opportunity"


def prepared_order_book(order_book):
    new_order_book = {'bids': [], 'asks': []}
    for bid in order_book['bids']:
        new_order_book['bids'].append([bid['p'], bid['v']])
    for ask in order_book['asks']:
        new_order_book['asks'].append([ask['p'], ask['v']])
    return new_order_book

   
def fetching_mexc_orderbook(tokenName): #Returns Order Book from Mexc with ASKS and BIDS
    for _ in range(3):
        try:
            with open('mexc_order_books/order_books.json', 'r') as f:
                all_order_book = json.load(f)
                token_order_book = all_order_book[tokenName+"USDT"]
                return prepared_order_book(token_order_book)
        except Exception as e:
            time.sleep(0.05)
    
    print(f"Error: Data is not available for {tokenName}")
    return 'Error:', {'code': -1121, 'msg': 'Invalid symbol.'}
    
            
def reading_tokens(): #Returns Token informations in form [token_name, token_address, token_decimal]
    f= open("tokens_info.txt", encoding='utf-8')
    lines = f.readlines()
    lstOfTokens = []
    for line in lines:
        lstOfTokens.append(line.split())
    return lstOfTokens


def fees_check(withdraw_info, solana_price, token_address, token_name):   
    amount_after_buy = withdraw_info[2] - withdraw_info[2] * 0.0005
    fee1= fetching_witdraw_fee(token_name) #returns (fee, boolean if withdraw is enabled)
    global amount_after_withdraw
    amount_after_withdraw = amount_after_buy - fee1[0]
    if amount_after_withdraw <= 0 or fee1[1] == False:
        return {
            'profit' : 0
        }
    
    
    amount_of_usdt_after_swap = get_amount_out(amount_after_withdraw, token_address, token_decimal, "buy")
    if amount_of_usdt_after_swap == None:
        return {
            'profit': 0
        }
    return {
        'profit': amount_of_usdt_after_swap - withdraw_info[1],
        'usdt_sum': withdraw_info[1],
        'usdt_got': amount_of_usdt_after_swap,}


def fetch_deposit_info(token_name):
    with open('withdrawal_info.json', 'r') as f:
        data = json.load(f)
    for asset in data:
        if asset['coin'] == token_name:
            return asset['networkList'][0]['depositEnable']


def fees_check_sell(withdraw_info, token_address, token_name):
    deposit_enable = fetch_deposit_info(token_name)
    amount_tokens_jup_bought = get_amount_out(withdraw_info[1] ,token_address, token_decimal, 'sell')
    if amount_tokens_jup_bought == None or deposit_enable==False:
        return {
            'profit' : 0
        }
    usdt_amount_on_mexc = amount_tokens_jup_bought * withdraw_info[0] 
    total_usdt_got = usdt_amount_on_mexc - usdt_amount_on_mexc*0.0005
    return{
        'profit':total_usdt_got - withdraw_info[1],
        'usdt_buying': withdraw_info[1],
        'tokens_got' : amount_tokens_jup_bought
    }


def button_click_sell(token_name, profit, usdt_invested, token_got, mexc_orderbook): #Creating Tkinter window with informations for Selling on MEXC
    if token_chain == "BSC":
        chain_name = "BINANCE SMART CHAIN"
        head_colour = "orange"
    elif token_chain == "BASE":
        chain_name = "BASE"
        head_colour = "blue"
    elif token_chain == "ETH":
        chain_name = "ETHEREUM"
        head_colour = "white"
    
    def on_button_click():
        root.destroy()  # Close the window when the button is clicked
        
    def pause_token():
        paused_tokens[token_name] = 0
        root.destroy()

    # Get screen information (detect multiple monitors)
    monitors = get_monitors()

    if len(monitors) > 1:
        second_monitor = monitors[1]  # Assuming the second monitor is at index 1
        window_x = second_monitor.x + second_monitor.width - 1500  # Position on the right side
        window_y = second_monitor.y + 200  # Slightly below the top
    else:
        # Fallback if only one monitor
        window_x = 100
        window_y = 100

    # Create the main window
    root = tk.Tk()
    root.state('zoomed')
    root.title("Popup Button")

    # Set window size
    root.geometry("1000x600+{}+{}".format(window_x, window_y))  # Positioning on second monitor
    root.configure(bg="black")
    
    frame = tk.Frame(root, bg="black")
    frame.pack(expand=True, fill="both")
    transfer_fee = get_transfer_fee(token_name)
    if transfer_fee == None:
        transfer_fee = "None"
        
    pause_button = tk.Button(frame, text="Pause", command=pause_token, bg='red')
        
    label_fee = tk.Label(frame, text=f'Transfer Fee: {transfer_fee}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    
    label25 = tk.Label(frame, text=f'{chain_name}', font=('Arial', 24), fg=f'{head_colour}', bg='black', wraplength=800, justify="center")
    label1 = tk.Label(frame, text='🔴🔴 MEXC SELL 🔴🔴', font=('Arial', 18), fg='firebrick', bg='black', wraplength=800, justify="center")
    label2 = tk.Label(frame, text=f'Token Name: {token_name}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label3 = tk.Label(frame, text=f'Profit for the trade: {profit}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label4 = tk.Label(frame, text=f'USDT To invest {usdt_invested}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label5 = tk.Label(frame, text=f'Number of the tokens to get {token_got}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label6 = tk.Label(frame, text=f'Mexc Order Book:', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label7 = tk.Label(frame, text=f'{mexc_orderbook}', font=('Arial', 14, 'bold'), fg='firebrick', bg='black', wraplength=800, justify="center")
    
    
    label25.pack(pady=20)
    if transfer_fee != "None":
        label_fee.pack(pady=10)
    pause_button.pack(pady=10)
    label1.pack(pady=(190, 10))
    label2.pack(pady=10)
    label3.pack(pady=10)
    label4.pack(pady=10)
    label5.pack(pady=10)
    label6.pack(pady=10)
    label7.pack(pady=10)
    
    
    
    # Create a button
    button = tk.Button(frame, text="Click Me!", command=on_button_click)
    button.pack(pady=20, padx=20)
    

    # Run the event loop
    root.mainloop()


def check_profit_jupiter(usdt_spent, tokens_got, token_address, token_name): #!!Need to add fees
    tokens_got -= tokens_got*0.0005
    #Withdraw fee
    with open('withdrawal_info.json', 'r') as f:
        data = json.load(f)
    for asset in data:
        if asset['coin'] == token_name:
            fee = asset['networkList'][0]['withdrawFee']
    
    tokens_got -= fee
    tokens_got -= tokens_got*0.0025
    
    token_decimal = token_decimal 
    usdt_to_get = get_amount_out(tokens_got, token_address, token_decimal, 'buy')
    if float(usdt_to_get) > usdt_spent:
        return (True, float(usdt_to_get))
    else:
        return (False, float(usdt_to_get))


def usdt_get_simulation_sell_on_mexc(mexc_order_book, tokens_got):
    prices = []
    sum_usdt = 0
    for order in mexc_order_book:
        if float(order[0][1]) > tokens_got:
            sum_usdt += float(order[0][0]) * float(order[0][1])
            tokens_got -= float(order[0][1])
            prices.append(float(order[0][0]))
        elif tokens_got<0:
            break
        else:
            sum_usdt += float(order[0][0]) * tokens_got
            tokens_got -= float(order[0][1])
            prices.append(float(order[0][0]))
            break
    return {
        'usdt_sum': sum_usdt,
        'price_for_selling': min(prices)
            }


def get_transfer_fee(token_name):
    with open('withdrawal_info.json', 'r') as f:
        data = json.load(f)
    
    for asset in data:
        if asset['coin'] == token_name:
            return asset['networkList'][0]["withdrawTips"]
        
    return None


def get_min_withdraw_amount(token_name):
    with open('withdrawal_info.json', 'r') as f:
        data = json.load(f)
    for asset in data:
        if asset['coin'] == token_name:
            return asset['networkList'][0]['minWithdrawAmount']


def get_profitable_orders(mexc_orderbook, blockchain_token_price, usdt_spent):
    new_list = [] #[[price, no_tokens]]
    order_no = 0
    for order in mexc_orderbook:
        if float(order[0][0]) < blockchain_token_price:
            order_no += 1
            if float(usdt_spent)>200 and order_no == 1:
                break
            total_usdt_order = float(order[0][0]) * float(order[0][1])
            usdt_spent += total_usdt_order
            if float(usdt_spent)>200 and order_no > 1:
                new_no_tokens = (total_usdt_order - (float(usdt_spent) - 200)) / float(order[0][0])
                new_list.append([float(order[0][0]), new_no_tokens])
                break
            else:
                new_list.append([float(order[0][0]), float(order[0][1])])
        else:
            break
    return new_list

                
def button_click_buy(token_name, profit, usdt_invested, usdt_got, mexc_orderbook): #Creating Tkinter window with informations for BUYING on MEXC
    if token_chain == "BSC":
        chain_name = "BINANCE SMART CHAIN"
        head_colour = "orange"
    elif token_chain == "BASE":
        chain_name = "BASE"
        head_colour = "blue"
    elif token_chain == "ETH":
        chain_name = "ETHEREUM"
        head_colour = "white"
    
    def on_button_click():
        root.destroy()  # Close the window when the button is clicked
        
    def pause_token():
        paused_tokens[token_name] = 0
        root.destroy()

    #def automatic_execution():
        #automatic_execution_buy(usdt_invested, usdt_got, mexc_orderbook, token_name, token_address, blockchain_token_price)
        
    # Get screen information (detect multiple monitors)
    monitors = get_monitors()

    if len(monitors) > 1:
        second_monitor = monitors[1]  # Assuming the second monitor is at index 1
        window_x = second_monitor.x + second_monitor.width - 1500  # Position on the right side
        window_y = second_monitor.y + 200  # Slightly below the top
    else:
        # Fallback if only one monitor
        window_x = 100
        window_y = 100

    # Create the main window
    root = tk.Tk()
    root.state('zoomed')
    root.title("Popup Button")

    # Set window size
    root.geometry("1000x600+{}+{}".format(window_x, window_y))  # Positioning on second monitor
    root.configure(bg="black")
    
    # Frame to center content vertically
    frame = tk.Frame(root, bg="black")
    frame.pack(expand=True, fill="both")  # Expands to fill available space
    
    transfer_fee = get_transfer_fee(token_name)
    if transfer_fee == None:
        transfer_fee = "None"
        
    pause_button = tk.Button(frame, text="Pause", command=pause_token, bg='red')
        
    label_fee = tk.Label(frame, text=f'Transfer Fee: {transfer_fee}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label25 = tk.Label(frame, text=f'{chain_name}', font=('Arial', 24), fg=f'{head_colour}', bg='black', wraplength=800, justify="center")
    label1 = tk.Label(frame, text='🟢🟢 MEXC BUY 🟢🟢', font=('Arial', 18), fg='lime green', bg='black', wraplength=800, justify="center")
    label2 = tk.Label(frame, text=f'Token Name: {token_name}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label3 = tk.Label(frame, text=f'Profit for the trade: {profit}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label4 = tk.Label(frame, text=f'USDT To invest: {usdt_invested}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label5 = tk.Label(frame, text=f'USDT To Get: {usdt_got}', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label6 = tk.Label(frame, text=f'Mexc Order Book:', font=('Arial', 14), fg='white', bg='black', wraplength=800, justify="center")
    label7 = tk.Label(frame, text=f'{mexc_orderbook}', font=('Arial', 14, 'bold'), fg='lime green', bg='black', wraplength=800, justify="center")
    
    
    label25.pack(pady=20)
    if transfer_fee != "None":
        label_fee.pack(pady=10)
    pause_button.pack(pady=10)
    label1.pack(pady=(190, 10))
    label2.pack(pady=10)
    label3.pack(pady=10)
    label4.pack(pady=10)
    label5.pack(pady=10)
    label6.pack(pady=10)
    label7.pack(pady=10)
    
    
    
    
    # Create a button
    button = tk.Button(frame, text="Click Me!", command=on_button_click)
    #button1 = tk.Button(frame, text="Automatic Execution", command=automatic_execution, width = 40, height=4, bg='orange')
    button.pack(pady=20, padx=20)
    #button1.pack(pady=20, padx=20)

    # Run the event loop
    root.mainloop()


def get_token_price(tokens): #Possible change
    token_prices = {}
    try:
        API_KEY = os.getenv("OKX_PRICE_ETH_API_KEY")
        SECRET = os.getenv("OKX_PRICE_ETH_SECRET")
        PASSPHRASE = os.getenv("OKX_PRICE_ETH_PASSPHRASE")
        PROJECT_ID = os.getenv("OKX_PRICE_ETH_PROJECT_ID")

        payload = []
        
        for token in tokens:
            payload.append({
                "chainIndex": '56' if token[1] == "BSC" else '1',  # Replace with actual chainIndex if different
                "tokenContractAddress": token[0],
            })
            
        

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

        # Construct request details
        timestamp = get_okx_timestamp()
        method = "POST"
        path = "/api/v6/dex/market/price-info"
        body = json.dumps(payload)

        # Generate signature
        signature = generate_signature(timestamp, SECRET, method, path, body)

        headers = {
            "OK-ACCESS-KEY": API_KEY,
            "OK-ACCESS-PROJECT": PROJECT_ID,
            "OK-ACCESS-SIGN": signature,
            "OK-ACCESS-PASSPHRASE": PASSPHRASE,
            "OK-ACCESS-TIMESTAMP": timestamp,
            "Content-Type": "application/json"
        }

        # Make the POST request with JSON body
        response = requests.post(
            "https://www.okx.com" + path,
            headers=headers,
            data=body  # use `data` with pre-dumped `body` to match signature
        )

        # Handle the response
        data = response.json()
        #print("OKX response:", data)
        
        temp_tkns = {}
        for token_info in data["data"]:
            temp_tkns[token_info["tokenContractAddress"]] = token_info["price"]
            
        
        
        for token in tokens:
            address = token[0]
            if address.lower() in temp_tkns:
                if temp_tkns[address.lower()] == None:
                    
                    token_prices[address] = None
                else:
                    token_prices[address] = float(temp_tkns[address.lower()])
            else:
                
                token_prices[address] = None
                
        token_prices["last_time_fetched"] = time.time()
        return token_prices
        

    except Exception as e:
        print("FATAL ERROR fetching okx price: ", e)
        return {f"{tokens[0][0]}": None, "last_time_fetched": time.time()}
        

def end_of_the_program(start_time): #Creating Tkinter Window for continuing Program or Quiting
    def stop_program_function():
        root.destroy()
        sys.exit()
        
    
    def continue_program_function():
        root.destroy()
        global program_runs
        program_runs = 0
        main()
        
    
    monitors=get_monitors()
    if len(monitors) > 1:
        second_monitor = monitors[1]
        window_x = second_monitor.x + second_monitor.width - 1500
        window_y = second_monitor.y + 200
    else:
        window_x = 100
        window_y = 100
        
    
    root = tk.Tk()
    root.state('zoomed')
    root.title('End of the Program')
    
    root.geometry("1000x600+{}+{}".format(window_x, window_y))
    root.configure(bg="black")
    
    label1 = tk.Label(root, text="PROGRAM HAS FINISHED RUNNING", font=('Arial', 20), fg='lemon chiffon', justify='center', bg='black')
    label2 = tk.Label(root, text=f"Program has been running for: {time.time()-start_time}", font=('Arial', 20), fg='lemon chiffon', justify='center', bg='black')
    label1.pack(pady=(350,10))
    label2.pack(pady=(10,10))
    
    stop_program_button = tk.Button(root, text='Quit Program', command=stop_program_function, width=40, height=4, bg='red')
    continue_program = tk.Button(root, text="Continue", command=continue_program_function, width = 40, height=4, bg='green')
    stop_program_button.pack(pady=(50,20))
    continue_program.pack(pady=(50,20))
    
    root.mainloop()


def check_folder_info(date): #Return True or False depending on existance of file
    folder_path = Path("history")

    # List all files in the directory
    file_names = [f.name for f in folder_path.iterdir() if f.is_file()]
    
    if date in file_names:
        return True
    else:
        return False


def writing_opportunity_to_json(usdt_in, usdt_out, profit, token_price, mexc_book, token_name, token_address, instruction): #Writing data to history folder
    #Getting current Date and time
    current_datetime = time.strftime("%Y-%m-%d %H:%M:%S")
    date_info = current_datetime.split()[0]+".json"

    folder_info = check_folder_info(date_info) #Returns true or False
    
    new_data = {
        "type": instruction,
        "date": current_datetime,
        "token_name": token_name,
        "token_address": token_address,
        "usdt_in": usdt_in,
        "usdt_out": usdt_out,
        "profit": profit,
        "token_price_on_solana": token_price,
        "mexc_order_book": mexc_book
    }
    
    #Logic for writing json files
    if folder_info:
        #If file exists
        try:
            # Read the existing data
            with open(f"history/{date_info}", "r") as file:
                data = json.load(file)
        except (json.JSONDecodeError):
            data = []
        data.append(new_data)
        with open(f"history/{date_info}", "w") as file:
            json.dump(data, file, indent=4)
    else:
        data=[]
        data.append(new_data)
        with open(f"history/{date_info}", "w") as file:
            json.dump(data, file, indent=4)
            

def open_browser(token_name, token_address, instruction):
    webbrowser.open_new_tab("https://www.mexc.com/exchange/{}_USDT".format(token_name))
    if instruction == "buy":
        if token_chain == "BSC":
            webbrowser.open_new_tab("https://dexscreener.com/bsc/{}".format(token_address))
            webbrowser.open_new_tab('https://kyberswap.com/swap/bnb/{}-to-usdt'.format(token_address))
        elif token_chain == "BASE":
            webbrowser.open_new_tab("https://dexscreener.com/base/{}".format(token_address))
            webbrowser.open_new_tab(f'https://kyberswap.com/swap/base/{token_address}-to-usdc')
            #webbrowser.open_new_tab('https://pancakeswap.finance/swap?chain=bsc&inputCurrency={}&outputCurrency=0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913'.format(token_address)) #!!!!!!!
    elif instruction == "sell":
        if token_chain == "BSC":
            webbrowser.open_new_tab("https://dexscreener.com/bsc/{}".format(token_address))
            webbrowser.open_new_tab('https://kyberswap.com/swap/bnb/usdt-to-{}'.format(token_address))
        elif token_chain == "BASE":
            webbrowser.open_new_tab("https://dexscreener.com/base/{}".format(token_address))
            webbrowser.open_new_tab(f'https://kyberswap.com/swap/base/usdc-to-{token_address}')
            #webbrowser.open_new_tab('https://pancakeswap.finance/swap?chain=bsc&inputCurrency=0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913&outputCurrency={}'.format(token_address)) #!!!!!!!

    
def main(): #Start of the program
    try:
        temp_token_prices = {'last_time_fetched': 0}
        global program_runs
        program_runs += 1
        #Getting time for tracking and calculating acount reclaim
        if program_runs == 1:
            start_time = time.time()
        

        #Reading tokens from tokens_info.txt file
        tokens = reading_tokens()
        
        #Getting withdraw FEE informations about tokens
        get_wihdraw_info_file(tokens)
        
        current_token_index = -1
        total_num_of_tokens = len(tokens)
        #Main Loop of program
        for token in tokens:
            current_token_index += 1
            #Getting Token price on Solana blockchain, Mexc OrderBook and declaring global Variable called for Token Decimal
            #print("Token processing: ", token[0])
            if token[0] in paused_tokens:
                if paused_tokens[token[0]]< 20:
                    paused_tokens[token[0]] += 1
                    continue
                else:
                    paused_tokens.pop(token[0])
                    
            global token_chain
            token_chain = token[3]
            
            mexc_price = fetching_mexc_orderbook(token[0])
            
            #---Getting Token price on Solana blockchain-----------------------------------------------------------------------------------------------------------------------------------------------------------------------
            if time.time()-temp_token_prices['last_time_fetched'] < 1.2:
                try:
                    solana_price = [temp_token_prices[token[1]], 00]
                except KeyError:
                    last_time_fetched = temp_token_prices['last_time_fetched']
                    time_to_wait = 1.2 - (time.time() - last_time_fetched)
                    time.sleep(time_to_wait)
                    continue
            else:
                tokens_for_sending = [] #Prepare 75 tokens for getting price
                last_token_index = current_token_index + 75
                if last_token_index > total_num_of_tokens:
                    temp_tokens_for_sending = tokens[current_token_index:]
                else:
                    temp_tokens_for_sending = tokens[current_token_index:last_token_index]
                    
                for temp_token in temp_tokens_for_sending:
                    tokens_for_sending.append([temp_token[1], temp_token[3]])
                    
                temp_token_prices = get_token_price(tokens_for_sending) #Return updated dic with new tokens and prices and last_time_fetched
                solana_price = [temp_token_prices[token[1]], 00]
            #---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------        
                
            
            #solana_price = get_token_price(token[1]) #Maybe needs change
            
            
            global token_decimal 
            token_decimal = int(token[2])

            
            #Simple Block for debugging purposes
            #print('fetching data for: {}'.format(token[0])) 
            #print('Token decimals: {}'.format(token_decimal))
            #print('Token Price: {}'.format(solana_price))
            
            #Handling problem in case token can't be found on MEXC or Solana Blockchain
            if solana_price[0] == None or mexc_price == ('Error:', {'code': -1121, 'msg': 'Invalid symbol.'}):
                
                print('Token not found: {}'.format(token[0]))
                print("\n ------------------------------------")
                print("\n")
                continue
                
            
            #Function Call to get information if there is arbitrage opportunity and returning list of possible bids or asks
            prc_compar = price_compare(mexc_price, solana_price)
            
            
            if prc_compar == "No arbitrage opportunity": #No asks
                #Checking for bids
                prc_compare_sell = price_compare_sell(mexc_price, solana_price)
                
                if prc_compare_sell == "No arbitrage opportunity": #No bids
                    continue
                else:
                    simulation_values1 = fees_check_sell(prc_compare_sell, token[1], token[0])
                    if simulation_values1['profit']> 0.4:
                        print("Profitable trade found")
                        remote_instructions_send("sell", token[0], token[1], simulation_values1['usdt_buying'], simulation_values1['profit'], simulation_values1['usdt_buying'], simulation_values1['tokens_got'], prc_compare_sell[3], solana_price[0])
                        continue
                    else:
                        continue
            else:
                simulation_values = fees_check(price_compare(mexc_price, solana_price), solana_price, token[1], token[0])
                if simulation_values['profit'] > 0.3:
                    print("Profitable trade found")
                    remote_instructions_send("buy", token[0], token[1], amount_after_withdraw, simulation_values['profit'], simulation_values['usdt_sum'], simulation_values['usdt_got'], prc_compar[3], solana_price[0])
                    continue
                else:
                    continue
        #Final function for Repeating program or
        if program_runs == 30:
            end_of_the_program(start_time)
        else:
            main()
    except KeyboardInterrupt:
        print("Program was interrupted by user.")
        end_of_the_program(start_time)


def remote_instructions_send(trade_type, token_name, token_address, copy_tokens, profit, usdt_invest, swap_result, order_book, blockchain_price):
    transfer_fee = get_transfer_fee(token_name)
    if transfer_fee == None:
        transfer_fee = "None"
    
    data = {"trade_type": trade_type, 
        "token_name": token_name, 
        "chain":token_chain,
        "token_address": token_address, 
        "copy_tokens": str(copy_tokens), 
        "profit": str(profit), 
        "usdt_invest": str(usdt_invest), 
        "swap_result": str(swap_result), 
        "order_book": order_book, 
        "transfer_fee": str(transfer_fee), 
        "program_type": "OKX", 
        "timestamp": str(time.time()), 
        "token_fee": str(transfer_fee),
        "blockchain_price": blockchain_price}
    
    if is_remote == False:
        send_local_instructions(data, token_name)
    else:
        data = json.dumps(data)
        data = data.encode('utf-8')
        send_instructions(data, token_name)
            

def send_local_instructions(data, token_name):
    print("Sending message to local program")
    socket.send_json(data)
    print("Message sent")
    
    #Wait for message to be recieved
    reply = socket.recv_json()
    print("Message recieved", reply)
    message = reply['message']
    if message == "pause":
        paused_tokens[token_name] = 0
    elif message == "quit":
        print("Quiting program")
        sys.exit()
    
    return
    
    

def send_instructions(data, token_name):
    try:
        attributes = {"event_type": "instructions"}
        future = publisher.publish(topic_path, data, **attributes)
        print("MESSAGE SENT:", future.result())
    except Exception as e:
        print("Error sending data to topic", e)
    
    #WAIT FOR MESSAGE TO BE RECIEVED    
    try:
        while True:
            response = subscriber_executed.pull(
                request={
                    "subscription": sub_exec_path,
                    "max_messages": 1,
                },
                timeout = 60
                )
            if response.received_messages:
                print("Message recieved")
                real_msg = response.received_messages[0].message.data.decode('utf-8')
                if real_msg == 'pause':
                    paused_tokens[token_name] = 0
                ack_ids = [m.ack_id for m in response.received_messages]
                subscriber_executed.acknowledge(request={"subscription": sub_exec_path, "ack_ids": ack_ids})
                if real_msg == 'quit':
                    print("Quiting program")
                    sys.exit()
                return
            else:
                print("NO MESSAGE RECIEVED, POLLING AGAIN...")
    except Exception as e:
        print("Error recieving data from topic", e)

main()
