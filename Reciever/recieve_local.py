import os
import utils.visuals as visuals
import threading
import queue
import zmq
from dotenv import load_dotenv, find_dotenv

main_stop_event = threading.Event()

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)

ZMQ_ETH_STRING = os.getenv("ETH_MAIN_ZMQ_SENDER")
ZMQ_BNB_STRING = os.getenv("BNB_BASE_MAIN_ZMQ_SENDER")
ZMQ_SOL_STRING = os.getenv("SOL_MAIN_ZMQ_SENDER")


global_queue = queue.Queue()

return_queue_bnb = queue.Queue()
return_queue_sol = queue.Queue()
return_queue_eth = queue.Queue()
return_queues = {'BSC': return_queue_bnb, 'SOL': return_queue_sol, 'ETH': return_queue_eth, 'BASE': return_queue_bnb}



def send_msg(chain, message, socket):
    if chain == 'BSC' or chain == 'BASE':
        socket.send_json(message)
    elif chain == 'ETH':
        socket.send_json(message)
    elif chain == 'SOL':
        socket.send_json(message)
        
    print(f"Message sent {chain}, {message}")

def eth_listen():
    context = zmq.Context()
    socket_eth = context.socket(zmq.REP)
    socket_eth.bind(ZMQ_ETH_STRING)
    socket_eth.setsockopt(zmq.RCVTIMEO, 5000)
    while not main_stop_event.is_set():
        try:
            message = socket_eth.recv_json()
            print(message)
            global_queue.put(message)
            while not main_stop_event.is_set():
                try:
                    message = return_queue_eth.get(timeout=5)
                    return_msg = {'message': message['data']}
                    send_msg('ETH', return_msg, socket_eth)
                    break
                except queue.Empty:
                    continue
        except zmq.Again:
            continue
        
def bnb_listen():
    context = zmq.Context()
    socket_bnb = context.socket(zmq.REP)
    socket_bnb.bind(ZMQ_BNB_STRING)
    socket_bnb.setsockopt(zmq.RCVTIMEO, 5000)
    while not main_stop_event.is_set():
        try:
            message = socket_bnb.recv_json()
            global_queue.put(message)
            while not main_stop_event.is_set():
                try:
                    message = return_queue_bnb.get(timeout=5)
                    return_msg = {'message': message['data']}
                    send_msg('BSC', return_msg, socket_bnb)
                    break
                except queue.Empty:
                    continue
        except zmq.Again:
            continue
        
def sol_listen():
    context = zmq.Context()
    socket_sol = context.socket(zmq.REP)
    socket_sol.bind(ZMQ_SOL_STRING)
    socket_sol.setsockopt(zmq.RCVTIMEO, 5000)
    while not main_stop_event.is_set():
        try:
            message = socket_sol.recv_json()
            global_queue.put(message)
            while not main_stop_event.is_set():
                try:
                    message = return_queue_sol.get(timeout=5)
                    return_msg = {'message': message['data']}
                    send_msg('SOL', return_msg, socket_sol)
                    break
                except queue.Empty:
                    continue
        except zmq.Again:
            continue


    
def main():
    eth_thread = threading.Thread(target=eth_listen)
    bnb_thread = threading.Thread(target=bnb_listen)
    sol_thread = threading.Thread(target=sol_listen)
    eth_thread.start()
    bnb_thread.start()
    sol_thread.start()
    try:
        visuals.start_tk(global_queue, return_queues)
    except Exception as e:
        print(f"Error: {e}")
    except KeyboardInterrupt:
        print("Keyboard interrupt received, exiting.")
    finally:
        main_stop_event.set()
        print("Main thread shut down.")
    
main()
    