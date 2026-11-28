import zmq
import subprocess
import time
import os
import json

# --- Configuration ---
POLL_TIMEOUT_MS = 50  # Time in ms to wait during poll (non-blocking read check)
HEARTBEAT_INTERVAL = 5  # Time in seconds before trying to restart a slow worker
MAX_READS_PER_SOCKET = 5  # Prevent reading too many messages from one worker at once
WORKER_TIMEOUT = 10  # Max allowed delay in seconds before killing all processes

# --- Load token list from file ---
with open("../tokens_info.txt", "r", encoding="utf-8") as f:
    token_list = [line.split()[0] for line in f.readlines()]

# --- Distribute tokens across workers ---
def assign_tokens_to_workers(token_list):
    worker_tokens_dict = {}
    temp_list = []
    current_worker = 0

    for i, token in enumerate(token_list):
        temp_list.append(token)
        # When we reach 20 tokens or it's the last token, assign to a worker
        if len(temp_list) == 19 or i == len(token_list) - 1:
            worker_tokens_dict[f"mexc_worker_{current_worker}.py"] = temp_list
            temp_list = []
            current_worker += 1

    return worker_tokens_dict

# --- Launch one worker process ---
def start_worker(worker_script, tokens):
    tokens_str = json.dumps(tokens)
    return subprocess.Popen(["python", worker_script, "--token_list", tokens_str])

# --- Launch all workers and return processes ---
def start_all_workers(token_list):
    worker_tokens_dict = assign_tokens_to_workers(token_list)
    processes = {}
    for worker_script, tokens in worker_tokens_dict.items():
        proc = start_worker(worker_script, tokens)
        print(f"Started {worker_script}")
        processes[worker_script] = proc
    return worker_tokens_dict, processes

# --- ZMQ Setup ---
ctx = zmq.Context()
receivers = {}
poller = zmq.Poller()

# --- Prepare sockets and polling ---
tokens_per_worker = assign_tokens_to_workers(token_list)

for i, worker_script in enumerate(tokens_per_worker):
    socket = ctx.socket(zmq.PULL)
    socket.setsockopt(zmq.RCVHWM, 1)  # High-water mark to prevent queue overflow
    path = f"tcp://127.0.0.1:{6000 + i}"
    socket.bind(path)
    receivers[worker_script] = socket
    poller.register(socket, zmq.POLLIN)
    print(f"Bound receiver for {worker_script} at {path}")

# --- Start the worker processes ---
worker_tokens, worker_processes = start_all_workers(token_list)

# --- Initialize tracking variables ---
last_msg_time = {worker: time.time() for worker in worker_tokens}  # Track last msg time
last_data_from_worker = {}  # Store last good message per worker
backup_list = []  # Backup list to recover from lost messages
last_write_time = time.time()  # Track time of last file write

# === MAIN LOOP ===
try:
    while True:
        socks = dict(poller.poll(POLL_TIMEOUT_MS))  # Non-blocking poll
        final_list = []  # This will hold the new data for this cycle
        now = time.time()

        # Loop through all workers and try to read latest messages
        for worker, socket in receivers.items():
            latest_msg = None

            if socket in socks and socks[socket] == zmq.POLLIN:
                read_count = 0
                try:
                    while read_count < MAX_READS_PER_SOCKET:
                        msg = socket.recv_json(flags=zmq.NOBLOCK)
                        latest_msg = msg  # Store the latest message
                        read_count += 1
                except zmq.Again:
                    pass  # No more messages for now

                if latest_msg:
                    # Message received — update timestamp and backup
                    last_msg_time[worker] = now
                    last_data_from_worker[worker] = latest_msg
                    final_list.append(latest_msg["worker_order_book"])
                else:
                    # No new message — use last known data
                    if worker in last_data_from_worker:
                        final_list.append(last_data_from_worker[worker]["worker_order_book"])

            else: 
                # No message at all from this worker
                time_diff = now - last_msg_time[worker]

                if time_diff > WORKER_TIMEOUT:
                        # If more than 10 seconds passed with no message, shut everything down
                        print(f"[FATAL] No message from {worker} in {int(time_diff)} seconds. Exiting.")
                        print("This likely indicates a WebSocket issue or worker freeze.")
                        raise SystemExit


                if worker in last_data_from_worker:
                    # Use backup if available
                    final_list.append(last_data_from_worker[worker]["worker_order_book"])

        # --- Restart workers if they go silent (but not dead) ---
        for worker, last_time in last_msg_time.items():
            if now - last_time > HEARTBEAT_INTERVAL:
                print(f"[RESTARTING] {worker} due to heartbeat timeout...")
                proc = worker_processes[worker]
                proc.terminate()
                proc.wait()
                new_proc = start_worker(worker, worker_tokens[worker])
                worker_processes[worker] = new_proc
                last_msg_time[worker] = now

        # --- Write to file every 1 second ---
        if now - last_write_time >= 1:
            final_dict = {}
            for worker_dict in final_list:
                final_dict.update(worker_dict)
            
            with open("order_books.json", "w") as f:
                json.dump(final_dict, f, indent=4)

            # Update the backup
            backup_list = final_list.copy()
            last_write_time = now

        # --- Prevent high CPU usage ---
        time.sleep(0.1)

# === SHUTDOWN ===
except KeyboardInterrupt:
    print("Exiting gracefully...")

except SystemExit:
    print("Shutting down due to fatal delay.")

finally:
    for proc in worker_processes.values():
        proc.terminate()
        proc.wait()
        print("Worker terminated.")
