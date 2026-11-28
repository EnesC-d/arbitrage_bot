from web3.utils.subscriptions import (LogsSubscription, LogsSubscriptionContext)
import asyncio
from web3 import AsyncWeb3, WebSocketProvider
import threading
import os
from dotenv import load_dotenv, find_dotenv

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)


MY_ADDRESS = os.getenv("ERC20_ADDRESS")


def wait_for_token_arrival(token_address, wss_rpc_url, stop_event):
    event_received = asyncio.Event()
    async def log_handler(
        handler_context: LogsSubscriptionContext,
    ) -> None:
        event_received.set()


    async def example(token_address, wss_rpc_url, stop_event):
        try:
            # connect to a node:
            async with AsyncWeb3(WebSocketProvider(wss_rpc_url)) as w3:
                
                
                sub1 = LogsSubscription(
                    label = "Token Transfer",
                    address = w3.to_checksum_address(
                            token_address
                        ),
                    topics = [
                        "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
                        None,
                        '0x000000000000000000000000' + MY_ADDRESS.lower()[2:]
                    ],
                    handler= log_handler
                )

                # subscribe to new block headers:
                subscription_id = await w3.subscription_manager.subscribe([sub1])
                print(subscription_id)

                
                manager_task = asyncio.create_task(
                    w3.subscription_manager.handle_subscriptions()
                )
                try:
                    # Wait for either event_received or stop_event or timeout
                    timeout = 1800  # 30 minutes
                    start_time = asyncio.get_event_loop().time()

                    while True:
                        # Exit if first event received
                        if event_received.is_set():
                            break

                        # Exit if stop_event triggered from Tkinter
                        if stop_event.is_set():
                            break

                        # Exit if timeout reached
                        elapsed = asyncio.get_event_loop().time() - start_time
                        if elapsed > timeout:
                            break

                        await asyncio.sleep(0.2)  # small delay to avoid busy loop
                finally: 
                    print("Stopping subscription...")
                    await w3.subscription_manager.unsubscribe(subscription_id)
                    manager_task.cancel()
                    try:
                        await manager_task
                    except asyncio.CancelledError:
                        pass
        except Exception as e:
            print(e)
            #UNSUBSCRIBE
            await w3.subscription_manager.unsubscribe(subscription_id)
            
    asyncio.run(example(token_address, wss_rpc_url, stop_event))