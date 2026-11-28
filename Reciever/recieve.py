import os
from google.cloud import pubsub_v1
import json
from dotenv import load_dotenv, find_dotenv
import utils.visuals as visuals
import threading
import queue

main_stop_event = threading.Event()

current_file_path = os.path.abspath(__file__)
current_directory = os.path.dirname(current_file_path)

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)

#GOOGLE CLOUD (PUB/SUB)
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")
credentials_path = os.path.join(current_directory, os.getenv("GCP_CREDENTIALS_PATH"))
os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = credentials_path
timeout = 5.0

global_queue = queue.Queue()
return_queue = queue.Queue()


def listen():
    subscriber = pubsub_v1.SubscriberClient()
    sub_path = f'projects/{GCP_PROJECT_ID}/subscriptions/instruction-sub'    
    
    def get_message(message):
        message.ack()
        print(f"Received message:\n {message.data}")
        temp_msg = message.data
        real_msg = json.loads(temp_msg.decode('utf-8'))
        process_return_message(real_msg)
        
    def process_return_message(message):
        global_queue.put(message)
        
        
    
    streaming_pull_future = subscriber.subscribe(sub_path, callback=get_message)
    
    try:
        main_stop_event.wait()
    except Exception as e:
        print(f"Error: {e}")
    finally:
        streaming_pull_future.cancel()
        print("Subscriber thread shut down.")


    with subscriber:
        try:
            streaming_pull_future.result()
        except TimeoutError:
            streaming_pull_future.cancel()
            streaming_pull_future.result()
            
            
def send():
    exec_publisher = pubsub_v1.PublisherClient()
    topic_path = f'projects/{GCP_PROJECT_ID}/topics/swap-instructions'
    while not main_stop_event.is_set():
        try:
            message = return_queue.get(timeout=5)
            chain = message['chain']
            if chain == 'BSC' or chain == 'BASE':
                attributes = {"event_type": "finished_erc20"}
            elif chain == 'ETH':
                attributes = {"event_type": "finished_eth"}
            elif chain == 'SOL':
                attributes = {"event_type": "finished_sol"}
            ret_msg = message['data'].encode('utf-8')
            future = exec_publisher.publish(topic_path, ret_msg, **attributes)
            print(f"Finishing message sent: {future.result()}")
        except queue.Empty:
            pass
        except Exception as e:
            print(f"Error: {e}")
            
    print("Sender thread shut down.")
        
    
    
    
def main():
    listener_thread = threading.Thread(target=listen)
    listener_thread.start()
    sender_thread = threading.Thread(target=send)
    sender_thread.start()
    try:
        visuals.start_tk(global_queue, return_queue)
    except Exception as e:
        print(f"Error: {e}")
    except KeyboardInterrupt:
        print("Keyboard interrupt received, exiting.")
    finally:
        main_stop_event.set()
        print("Main thread shut down.")
    
main()
    