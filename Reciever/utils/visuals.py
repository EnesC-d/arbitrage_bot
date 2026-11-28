import tkinter as tk
import pyperclip
from screeninfo import get_monitors
import webbrowser
from utils import mexc_func as mexc
import threading
from utils import erc20_rpc as erc20
from utils import sol_rpc as sol
from dotenv import load_dotenv, find_dotenv
import os
import queue


dotenv_path = find_dotenv()
load_dotenv(dotenv_path)

def start_tk(global_queue, return_queues):
    def create_exec_window(root, message):
        one_exec(
            root,
            return_queues,
            message['token_name'], 
            message['token_address'], 
            message['profit'], 
            message['usdt_invest'], 
            message['swap_result'], 
            message['order_book'], 
            message['chain'], 
            message['trade_type'], 
            message['program_type'], 
            message['token_fee'], 
            message['copy_tokens'], 
            message['blockchain_price']
        )
        
    
    def check_global_queue():
        try:
            data = global_queue.get_nowait()
            
            create_exec_window(root, data)
        except queue.Empty:
            pass
        finally:
            root.after(20, check_global_queue)
    
    root = tk.Tk()
    root.withdraw()
    
    root.after(20, check_global_queue)
    try:
        root.mainloop()
    except Exception as e:
        print(f"Error: {e}")
    
    
def one_exec(root_obj, return_queues, token_name: str, token_address: str, profit: float, usd_invested: float, tokens_got: float, mexc_order_book: list, original_chain: str, instruction: str, quote_program: str, token_fee = 0.0, tokens = None, blockchain_price = "0"):
    mexc_orderbook = []
    for order in mexc_order_book:
        mexc_orderbook.append([{"p": order[0][0], "v": order[0][1]}, order[1]])
        
    if token_fee == None or token_fee == "None":
        token_fee = 0.0
    else:
        token_fee = get_percentage_fee(token_fee)
        
    if token_fee == 0:
        fee_color = "red"
    else:
        fee_color = "white"
        
    
    #Check for chains
    if original_chain == "SOL":
        chain = "Solana"
        head_color = "#be29ec"
        position = 0
        WSS_RPC = os.getenv("WSS_RPC_SOL")
    elif original_chain == "BSC":
        chain = "Binance Smart Chain"
        head_color = "orange"
        position = 1
        WSS_RPC = os.getenv("WSS_RPC_BSC")
    elif original_chain == "BASE":
        chain = "Base"
        head_color = "#007bff"
        position = 1
        WSS_RPC = os.getenv("WSS_RPC_BASE")
    elif original_chain == "ETH":
        chain = "Ethereum"
        head_color = "white"
        position = 2
        WSS_RPC = os.getenv("WSS_RPC_ETH")
        
    if instruction == "buy":
        helper_function(token_name, token_address, instruction, chain, tokens)
        border_color = "#90ee90"
    elif instruction == "sell":
        helper_function(token_name, token_address, instruction, chain, usd_invested)
        border_color = "#FF0000"
        
    
    result_container = ['fin']
        
    def on_button_click():
        return_queue = return_queues[original_chain]
        return_queue.put({
            'chain': original_chain,
            'data': "fin"
            })
        root.destroy()
        
    
    def pause_token():
        return_queue = return_queues[original_chain]
        return_queue.put({
            'chain': original_chain,
            'data': "pause"
        })
        root.destroy()
        
    def copy_address():
        pyperclip.copy(token_address)
        
    def copy_value(value):
        pyperclip.copy(value)
        
    def quit_program():
        return_queue = return_queues[original_chain]
        return_queue.put({
            'chain': original_chain,
            'data': "quit"
        })
        root.destroy()
        
    def cancel_withdraw(withdraw_id, withdraw_frame):
        withdraw_cancel = mexc.cancel_withdraw(withdraw_id)
        if 'msg' in withdraw_cancel:
            error_label = tk.Label(inner, text=f"{withdraw_cancel['msg']}", font=("Arial", 12), bg="black", fg = "red")
            error_label.pack()
            return
        order_book_container.pack(pady=10)
        withdraw_button.pack(pady=50)
        withdraw_frame.pack_forget()
        
        
    def withdraw_button():
        def check_thread(label_status, button_cancel, stop_event, listener_thread):
            if listener_thread.is_alive():
                root.after(50, check_thread, label_status, button_cancel, stop_event, listener_thread)
            else:
                stop_event.clear()
                label_status.config(text="STATUS: Completed")
                button_cancel.pack_forget()
                
        
        withdraw_info = mexc.full_withdraw(token_name, chain)
        if 'msg' in withdraw_info:
            error_label = tk.Label(inner, text=f"{withdraw_info['msg']}", font=("Arial", 12), bg="black", fg = "red")
            error_label.pack()
            return
        
        #Withdrawal Success 
        order_book_container.pack_forget()
        withdraw_button.pack_forget()
        withdraw_frame = tk.Frame(inner, bg="black")
        withdraw_frame.pack()
        label_price = tk.Label(withdraw_frame, text=f"Blockchain Price: {blockchain_price}", font=("Arial", 12), bg="black", fg = "white")
        label_price.pack(pady=30)
        label_status = tk.Label(withdraw_frame, text=f"STATUS: Pending", font=("Arial", 12), bg="black", fg = "white")
        label_status.pack(pady=30)
        button_cancel = tk.Button(withdraw_frame, text="Cancel", command=lambda: cancel_withdraw(withdraw_info['id'], withdraw_frame), bg="red", fg="white", font=("Arial", 10), height=2, width=12)
        button_cancel.pack(pady=30)
        
        stop_event = threading.Event()
        if chain == "Solana":
            listener_thread = threading.Thread(target=sol.wait_for_token_arrival, args=(token_address, WSS_RPC, stop_event))
        else:
            listener_thread = threading.Thread(target=erc20.wait_for_token_arrival, args=(token_address, WSS_RPC, stop_event))
        listener_thread.start()
        
        root.after(50, check_thread, label_status, button_cancel, stop_event, listener_thread)
        
    
    monitors = get_monitors()
    
        
    root = tk.Toplevel(root_obj)
    root.title(f"MEXC - {token_name}- {instruction}")
    
    vertical_monitor = check_vertical_monitor(monitors)
    
    if vertical_monitor:
        sHeight = int(1920/4)
        sWidth = int(900)
        if len(monitors) > 2:
            root.geometry(f"{sWidth}x{sHeight}+-1000+{sHeight*position}")
        else:
            first_monitor = monitors[0]
            root.geometry(f"{sWidth}x{sHeight}+{first_monitor.x}+{first_monitor.y}")
    
    else:
        sHeight = int(1920/4)
        sWidth = int(900)
        if len(monitors) > 1:
            if position == 2:
                root.geometry(f"{sWidth}x{sHeight}+{1920+30}+500")
            else:
                root.geometry(f"{sWidth}x{sHeight}+{1920 + sWidth*position + 30}+0")
    
    
    
    frame = tk.Frame(root, background = border_color, bd=2)
    frame.pack(fill="both", expand=True)
    
    inner = tk.Frame(frame, background = "black")
    inner.pack(fill="both", expand=True)
    
    tk.Label(inner, text=f"{chain}", font=("Arial", 12), bg="black", fg=head_color).pack()
    tk.Label(inner, text=f"({quote_program}) with fee {float(token_fee)}%", font=("Arial", 9), bg="black", fg=fee_color).pack()
    label3 = tk.Label(inner, text=token_name, font=("Arial", 12), bg="black", fg = "white")
    label3.pack()
    label3.bind("<Button-1>", lambda e: copy_address()) 
    label3.config(cursor="hand2")
    swap_container = tk.Frame(inner, bg="black")
    swap_container.pack()
    if instruction == "buy":
        label10 =tk.Label(swap_container, text=f"{tokens} =", font=("Arial", 11), bg="black", fg = border_color)
        label11 = tk.Label(swap_container, text=f"{round(float(tokens_got), 2)}    ({round(float(usd_invested), 2)})", font=("Arial", 11), bg="black", fg = border_color)
        label10.pack(padx = 10, side=tk.LEFT)
        label10.bind("<Button-1>", lambda e: copy_value(tokens))
        label10.config(cursor="hand2")
        label11.pack(padx = 10, side=tk.RIGHT)
        label11.bind("<Button-1>", lambda e: copy_value(tokens_got))
        label11.config(cursor="hand2")
    elif instruction == "sell":
        label10 =tk.Label(swap_container, text=f"{round(float(usd_invested), 2)} =", font=("Arial", 11), bg="black", fg = border_color)
        label11 = tk.Label(swap_container, text=f"{tokens_got}", font=("Arial", 11), bg="black", fg = border_color)
        label10.pack(padx = 10, side=tk.LEFT)
        label10.bind("<Button-1>", lambda e: copy_value(usd_invested))
        label10.config(cursor="hand2")
        label11.pack(padx = 10, side=tk.RIGHT)
        label11.bind("<Button-1>", lambda e: copy_value(tokens_got))
        label11.config(cursor="hand2")
        
    tk.Label(inner, text=f"Profit: {profit}", font=("Arial", 10), bg="black", fg = "white").pack()
    order_book_container = tk.Frame(inner, highlightbackground="white", highlightthickness=1, bg="black")
    order_book_container.pack(pady=10)
    left_order_book_containter = tk.Frame(order_book_container, bg="black", highlightbackground="white", highlightthickness=1, border=2)
    right_order_book_containter = tk.Frame(order_book_container, highlightbackground="white", highlightthickness=1, bg="black")
    left_order_book_containter.pack(side=tk.LEFT, ipadx=10)
    right_order_book_containter.pack(side=tk.TOP, ipadx=10)
    
    lo = len(mexc_orderbook)
    FONT_SIZES = {20: 6, 19: 6, 18: 7, 17: 7, 16: 8, 15:8, 14: 8, 13: 8, 12: 8, 11:8, 10:8, 9:8, 8:8, 7:8, 6:8, 5:8, 4:8, 3:8, 2:8, 1:8}
    
    font = FONT_SIZES[lo]
    
    
    #Place orders 1-left 2-right 3-left...
    counter = 0
    for order in mexc_orderbook:
        counter += 1
        if counter % 2 == 1:
            tk.Label(left_order_book_containter, text=f"{order[0]['p']} -- {order[0]['v']} -- {round(float(order[1]), 2)}", font=("Arial", font), bg="black", fg = border_color, highlightbackground="white", highlightthickness=0.5).pack(fill='both', expand=True)
        else:
            tk.Label(right_order_book_containter, text=f"{order[0]['p']} -- {order[0]['v']} -- {round((float(order[1])), 2)}", font=("Arial", font), bg="black", fg = border_color, highlightbackground="white", highlightthickness=0.5).pack(fill='both', expand=True)
    
    
    final_containter  = tk.Frame(inner, bg="black")
    final_containter.pack()
    button1 = tk.Button(final_containter, text="Continue", command=on_button_click, bg="lightgreen", fg="black", font=("Arial", 12))
    button2 = tk.Button(final_containter, text="Pause", command=pause_token, bg="orange", fg="white", font=("Arial", 8))
    button3 = tk.Button(final_containter, text="Quit", command=quit_program, bg="red", fg="white", font=("Arial", 8))
    button2.pack(side=tk.LEFT, padx = 40)
    button3.pack(side=tk.RIGHT, padx = 40)
    button1.pack(side=tk.LEFT, fill="x", expand=True, padx = 40)
    
    
    #Withdraw button for Buy side
    if instruction == "buy":
        withdraw_button = tk.Button(inner, text="Withdraw", command=withdraw_button, bg="white", fg="black", font=("Arial", 10), height=2, width=12)
        withdraw_button.pack(pady=50)
    


def get_percentage_fee(withdraw_tips):
    if withdraw_tips == None or withdraw_tips == "0":
            return 0
        
    num_string = ""
    for i in range(len(withdraw_tips)):
        if withdraw_tips[i] == "%":
            for j in range(1, i):
                temp_char = withdraw_tips[i - j]
                if temp_char.isdigit() or temp_char == "." or temp_char == " ":
                    num_string = temp_char + num_string
                else:
                    break
    
    if num_string == "":
        return 0
    return float(num_string)



def helper_function(token_name, token_address, instruction, token_chain, copy_tokens):
    webbrowser.open_new_tab("https://www.gate.com/trade/{}_USDT".format(token_name)) #Change
    #webbrowser.open_new_tab("https://www.mexc.com/exchange/{}_USDT".format(token_name))
    pyperclip.copy(copy_tokens)
    if instruction == "buy":
        if token_chain == "Binance Smart Chain":
            webbrowser.open_new_tab("https://dexscreener.com/bsc/{}".format(token_address))
            webbrowser.open_new_tab('https://kyberswap.com/swap/bnb/{}-to-usdt'.format(token_address))
            #webbrowser.open_new_tab('https://swap.defillama.com/?chain=bsc&from={}&tab=swap&to=0x55d398326f99059ff775485246999027b3197955'.format(token_address))
        elif token_chain == "Base":
            webbrowser.open_new_tab("https://dexscreener.com/base/{}".format(token_address))
            webbrowser.open_new_tab(f'https://kyberswap.com/swap/base/{token_address}-to-usdc')
            #webbrowser.open_new_tab('https://swap.defillama.com/?chain=base&from={}&tab=swap&to=0x833589fcd6edb6e08f4c7c32d4f71b54bda02913'.format(token_address))
        elif token_chain == "Ethereum":
            webbrowser.open_new_tab("https://dexscreener.com/ethereum/{}".format(token_address))
            #webbrowser.open_new_tab(f'https://kyberswap.com/swap/eth/{token_address}-to-usdt')
            webbrowser.open_new_tab(f'https://swap.defillama.com/?chain=ethereum&from={token_address}&tab=swap&to=0xdac17f958d2ee523a2206206994597c13d831ec7')
        elif token_chain == "Solana":
            webbrowser.open_new_tab("https://dexscreener.com/solana/{}".format(token_address))
            webbrowser.open_new_tab('https://jup.ag/swap?sell={}&buy=Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB'.format(token_address))
    elif instruction == "sell":
        if token_chain == "Binance Smart Chain":
            webbrowser.open_new_tab("https://dexscreener.com/bsc/{}".format(token_address))
            webbrowser.open_new_tab('https://kyberswap.com/swap/bnb/usdt-to-{}'.format(token_address))
            #webbrowser.open_new_tab('https://swap.defillama.com/?chain=bsc&from=0x55d398326f99059ff775485246999027b3197955&tab=swap&to={}'.format(token_address))
        elif token_chain == "Base":
            webbrowser.open_new_tab("https://dexscreener.com/base/{}".format(token_address))
            webbrowser.open_new_tab(f'https://kyberswap.com/swap/base/usdc-to-{token_address}')
            #webbrowser.open_new_tab('https://swap.defillama.com/?chain=base&from=0x833589fcd6edb6e08f4c7c32d4f71b54bda02913&tab=swap&to={}'.format(token_address))
        elif token_chain == "Ethereum":
            webbrowser.open_new_tab("https://dexscreener.com/ethereum/{}".format(token_address))
            webbrowser.open_new_tab(f'https://swap.defillama.com/?chain=ethereum&from=0xdac17f958d2ee523a2206206994597c13d831ec7&tab=swap&to={token_address}')
        elif token_chain == "Solana":
            webbrowser.open_new_tab("https://dexscreener.com/solana/{}".format(token_address))
            webbrowser.open_new_tab('https://jup.ag/swap?sell=Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB&buy={}'.format(token_address))
            
            
def check_vertical_monitor(monitors):
    for monitor in monitors:
        if monitor.height > monitor.width:
            return True
        
    return False
            
