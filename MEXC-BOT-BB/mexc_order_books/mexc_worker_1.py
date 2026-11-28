import zmq
import argparse
import json
import time
import os
import asyncio
import websockets
from datetime import datetime
import mexc_proto.PushDataV3ApiWrapper_pb2 as PushDataV3ApiWrapper_pb2
from google.protobuf.json_format import MessageToDict


# --- Setup ---
script_name = os.path.basename(__file__)
worker_id = script_name.split(".")[0]
id_num = int(worker_id.split("_")[2])

# Parse token list
parser = argparse.ArgumentParser(description="Worker script for MEXC WebSocket")
parser.add_argument("--token_list", required=True)
args = parser.parse_args()
token_list = json.loads(args.token_list)

# ZMQ setup
context = zmq.Context()
sender = context.socket(zmq.PUSH)
sender.setsockopt(zmq.SNDHWM, 100)
sender.connect(f"tcp://127.0.0.1:{7100 + id_num}")

# MEXC subscription format
subscriptions = [f"spot@public.limit.depth.v3.api.pb@{token}USDT@10" for token in token_list]

# Shared data structures
order_book_data = {}
tokens_loaded = set()
counter = 0


def parse_depth_message(binary_data: bytes):
    """
    Decompress & decode a MEXC Protobuf depth message to Python dict
    """
    try:
        final_dict = {}
            
        # Step 2: Decode using PushDataV3ApiWrapper
        wrapper = PushDataV3ApiWrapper_pb2.PushDataV3ApiWrapper()
        wrapper.ParseFromString(binary_data)
            
        # Convert protobuf to Python dict
        data_dict = MessageToDict(wrapper, preserving_proto_field_name=True)
        
        final_dict['s'] = data_dict['symbol']
        final_dict['t'] = data_dict['sendTime']
        final_dict['d'] = {}
        final_dict['d']['bids'] = []
        final_dict['d']['asks'] = []
    
        if 'bids' in data_dict['publicLimitDepths']:
            for bid in data_dict['publicLimitDepths']['bids']:
                final_dict['d']['bids'].append({
                    'p': bid['price'],
                    'v': bid['quantity']
                })
        else:
            final_dict['d']['bids'] = []
        
        if 'asks' in data_dict['publicLimitDepths']:
            for ask in data_dict['publicLimitDepths']['asks']:
                final_dict['d']['asks'].append({
                    'p': ask['price'],
                    'v': ask['quantity']
                })
        else:
            final_dict['d']['asks'] = []
        
        
        return final_dict
    except Exception as e:
        print(f"Mexc_worker_21 data_dict: {data_dict['publicLimitDepths']['bids']}")
        print(f"Error parsing depth message: {e}")


async def subscribe_and_collect():
    global counter, order_book_data, tokens_loaded

    uri = "wss://wbs-api.mexc.com/ws"

    async with websockets.connect(uri) as ws:
        subscribe_message = {
            "method": "SUBSCRIPTION",
            "params": subscriptions
        }
        await ws.send(json.dumps(subscribe_message))

        while True:
            try:
                message = await ws.recv()
                
                if isinstance(message, str):
                    # Handle JSON heartbeats/pings
                    continue
                
                ob = parse_depth_message(message)

                if "d" in ob and "s" in ob:
                    token = ob["s"]

                    # Ignore duplicate tokens in one cycle
                    if token in tokens_loaded:
                        continue

                    # Store only the first valid update for this token in the current cycle
                    
                    order_book_data[token] = {
                        "bids": ob["d"]["bids"][:10],
                        "asks": ob["d"]["asks"][:10],
                        "timestamp": datetime.fromtimestamp(float(ob["t"]) / 1000).strftime("%Y-%m-%d %H:%M:%S")
                    }
                    tokens_loaded.add(token)

                    # If all tokens have reported once — send the full batch
                    if len(tokens_loaded) == len(token_list):
                        counter += 1
                        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

                        full_data = {
                            "worker_name": worker_id,
                            "worker_order_book": order_book_data.copy(),
                            "counter": counter,
                            "timestamp": timestamp
                        }

                        try:
                            sender.send_json(full_data, flags=zmq.NOBLOCK)
                        except zmq.Again:
                            print(f"[{worker_id}] Send buffer full, skipping message {counter}")

                        
                        await asyncio.sleep(0.1)
                        # Reset for the next full cycle
                        tokens_loaded.clear()
                        order_book_data.clear()

                        
            except Exception as e:
                print(f"[{worker_id}] Error in WebSocket: {e}")
                break

async def main():
    while True:
        try:
            await subscribe_and_collect()
        except websockets.exceptions.ConnectionClosedError:
            print("Connection closed, reconnecting in 3 seconds...")
            await asyncio.sleep(3)
        except Exception as e:
            print(f"Unexpected error: {e}, retrying in 5 seconds...")
            await asyncio.sleep(5)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nWebSocket connection closed by user")
