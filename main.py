import csv
import sys
import json
import random
import cloudscraper
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from fake_useragent import UserAgent
from functools import lru_cache
from typing import List, Dict, Any

# === CLI HELPERS ===
def print_progress_bar(current, total, prefix='Progress', suffix='Complete', length=50, fill='█', print_end="\r"):
    """Print a progress bar to the terminal"""
    percent = ("{0:.1f}").format(100 * (current / float(total)))
    filled_length = int(length * current // total)
    bar = fill * filled_length + '-' * (length - filled_length)
    print(f'\r{prefix} |{bar}| {percent}% {suffix}', end=print_end)
    if current == total:
        print()

def print_section_header(title, width=80):
    """Print a formatted section header"""
    print("\n" + "=" * width)
    print(f"{title:^{width}}")
    print("=" * width)

def print_wallet_header(wallet_index, total_wallets, wallet_address):
    """Print a clean wallet processing header"""
    progress_percent = (wallet_index / total_wallets) * 100
    print_section_header(f"WALLET {wallet_index}/{total_wallets} ({progress_percent:.1f}%): {wallet_address}")

def print_error(message, wallet=None):
    """Print formatted error message"""
    prefix = f"[ERROR - {wallet}]" if wallet else "[ERROR]"
    print(f"\n🔴 {prefix} {message}")

def print_warning(message, wallet=None):
    """Print formatted warning message"""
    prefix = f"[WARNING - {wallet}]" if wallet else "[WARNING]"
    print(f"\n⚠️  {prefix} {message}")

def print_success(message, wallet=None):
    """Print formatted success message"""
    prefix = f"[SUCCESS - {wallet}]" if wallet else "[SUCCESS]"
    print(f"\n✅ {prefix} {message}")

def print_info(message, indent=0):
    """Print formatted info message"""
    spaces = "  " * indent
    print(f"{spaces}ℹ️  {message}")

def print_step(step_num, total_steps, description, indent=0):
    """Print a step in a process"""
    spaces = "  " * indent
    print(f"{spaces}📝 Step {step_num}/{total_steps}: {description}")

def print_summary_table(headers, rows, title=None):
    """Print a nicely formatted table"""
    if title:
        print(f"\n{title}")
        print("-" * len(title))
    
    if not rows:
        print("No data to display")
        return
    
    # Calculate column widths
    all_rows = [headers] + rows
    col_widths = [max(len(str(row[i])) for row in all_rows) for i in range(len(headers))]
    
    # Create separator
    separator = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"
    
    def format_row(row):
        return "| " + " | ".join(f"{str(cell):<{col_widths[i]}}" for i, cell in enumerate(row)) + " |"
    
    # Print table
    print(separator)
    print(format_row(headers))
    print(separator)
    for row in rows:
        print(format_row(row))
    print(separator)

def shorten(s: str) -> str:
    return f"{s[:4]}...{s[-5:]}" if len(s) >= 9 else s

def checkTxIsBuy(txData: dict) -> bool:
    for msg in txData["result"]["meta"].get("logMessages", []):
        #check if any of the messages have any form of sell in lower or upper case
        if "sell" in msg.lower():
            return False
        if "buy" in msg.lower():
            return True
    return True

def getFeeInfo(txData: dict):
    feePaidTo = {}
    feePaid = 0
    for instr in txData["result"]["transaction"]["message"]["instructions"]:
        if "parsed" in instr and instr["parsed"].get("type") == "transfer":
            info = instr["parsed"].get("info", {})
            dest = info.get("destination")
            lamports = int(info.get("lamports", 0))
            if dest in feeWallets:
                solAmount = lamports / 1_000_000_000
                feePaidTo[feeWallets[dest]] = solAmount
                feePaid += solAmount
    return feePaidTo, feePaid

def getSolAmountBought(txData: dict) -> float:
    solAmount = 0
    for group in txData["result"]["meta"].get("innerInstructions", []):
        for instr in group.get("instructions", []):
            if instr.get("program") == "system":
                parsed = instr.get("parsed")
                if parsed and parsed.get("type") == "transfer":
                    lamports = parsed.get("info", {}).get("lamports")
                    if lamports:
                        solAmount += lamports / 1e9
    return solAmount


botAccounts = {
    "LUNARCc6FmA3hzPrwmXW3z6RNX1MYXhKS4opYoqCm9P": "Lunar",
    "vs1ongEMwP15z6RKykbUbWwAf8WXFKNTLkfEr5JN6K7": "VisionAIO",
    "7HeD6sLLqAnKVRuSfc1Ko3BSPMNKWgGTiWLKXJF31vKM": "Bloom",
    "b1oomGGqPKGD6errbyfbVMBuzSC8WtAAYo8MwNafWW1": "Bloom",
    "GengarGzVQiNwzmXFC6sz3oT4HY91MnV26nDX6z2U97V": "SharpAIO",
    "A1akazamWUPTYbXJyGPXDi27K8RqVXNAZ4g2KzYmw4hq": "SharpAIO",
    "minTcHYRLVPubRK8nt6sqe2ZpWrGDLQoNLipDJCGocY": "Mintech",
    "BANANAjs7FJiPQqJTGFzkZJndT9o7UmKiYYGaJz6frGu": "Banana Gun",
    "AeNDwjA8xDBi9pjYqvY1iPtSYgR8XyG1GNHMgPR1uWcv": "StarkDex Bot",
    "TrwizbEgkEHnL59B5how77Jf2Udw1v4duAuUXDDwu4o": "TradeWiz",
    "CABAL69DYBisjkdHxwVktMy2TPHYVYc2D3UDQQ2DLwKM": "Cabal Bot",
    "b1oodtXw4tigt8MoRcRrWUGCW31WeFUtFMsFgwQpSQ9": "Blood",
    "b1oodsU6wfkFxkXKU9hTXPzHisopCbE1NKP5RFQLy7e": "Blood",
    "PEPPER3dYQpY2TTqHp3XinzRu519X7GswmVNb5tqK8L": "Peppermints",
    "King7ki4SKMBPb3iupnQwTyjsq294jaXsgLmJo8cb7T": "King Bot (??)",
    "NoVA1TmDUqksaj2hB1nayFkPysjJbFiU76dT4qPw2wm": "NoVA",
    "MaestroAAe9ge5HTc64VbBQZ6fP77pwvrhM8i1XWSAx": "Maestro",
    "troY36YiPGqMyAYCNbEqYCdN2tb91Zf7bHcQt7KUi61": "Trojan",
    "AxiomQpD1TrYEHNYLts8h3ko1NHdtxfgNgHryj2hJJx4z": "Axiom",
    "Axiom3a2w1UbMt2SMgqSvRiuJFTPusDhwKamNgPTeNQ9": "Axiom",
    "AxiomxSitiyXyPjKgJ9XSrdhsydtZsskZTEDam3PxKcC": "Axiom",
    "AxiomfHaWDemCFBLBayqnEnNwE6b7B2Qz3UmzMpgbMG6": "Axiom",
    "6m2CDdhRgxpH4WjvdzxAYbGxwdGUz5MziiL5jek2kBma": "OKX",
    "BANANAjs7FJiPQqJTGFzkZJndT9o7UmKiYYGaJz6frGu": "Banana Gun",
    "BSfD6SHZigAfDWSjzD5Q41jw8LmKwtmjskPH9XW1mrRW": "Photon",
    "HgoHJy31rnpmm99CaoKn72g1QDLf6A8vzqEKAXCyBFv5": "Hog",
    "GMGNEaLkcH1QFd5buhBH4511bX9D2NHWeYcMFASNY9qC": "GMGN",
    "BrdKNnNhTVE2N8HuGyCaY5WJCi6XTLqGHDBsv5xKHREi": "StarkDex Bot"
}

feeWallets = {
    "9yMwSPk9mrXSN7yDHUuZurAh1sjbJsfpUqjZ7SvVtdco": "Trojan",
    "AaG6of1gbj1pbDumvbSiTuJhRCRkkUNaWVxijSbWvTJW": "Axiom",
    "97VmzkjX9w8gMFS2RnHTSjtMEDbifGXBq9pgosFdFnM": "TradeWiz",
    "BB5dnY55FXS1e1NXqZDwCzgdYJdMCj3B92PU6Q5Fb6DT": "GMGN",
    "28KqHiudrpzfVkVWQ1jztQ2Aarf4W3CvTitjWEqTCkpA": "BullX",
    "HWEoBxYs7ssKuudEjzjmpfJVX7Dvi7wescFsVx2L5yoY": "Bloxroute",
    "7ks326H4LbMVaUC8nW5FpC5EoAf5eK5pf4Dsx4HDQLpq": "Bloxroute",
    "TEMPaMeCRFAS9EKF53Jd6KpHxgL47uWLcpFArU1Fanq": "Temporal",
    "noz3jAjPiHuBPqiSPkkugaJDkJscPuRhYnSpbi8UvC4": "Temporal",
    "noz3str9KXfpKknefHji8L1mPgimezaiUyCHYMDv1GE": "Temporal",
    "noz6uoYCDijhu1V7cutCpwxNiSovEwLdRHPwmgCGDNo": "Temporal",
    "noz9EPNcT7WH6Sou3sr3GGjHQYVkN3DNirpbvDkv9YJ": "Temporal",
    "nozc5yT15LazbLTFVZzoNZCwjh3yUtW86LoUyqsBu4L": "Temporal",
    "nozFrhfnNGoyqwVuwPAW4aaGqempx4PU6g6D9CJMv7Z": "Temporal",
    "nozievPk7HyK1Rqy1MPJwVQ7qQg2QoJGyP71oeDwbsu": "Temporal",
    "noznbgwYnBLDHu8wcQVCEw6kDrXkPdKkydGJGNXGvL7": "Temporal",
    "nozNVWs5N8mgzuD3qigrCG2UoKxZttxzZ85pvAQVrbP": "Temporal",
    "nozpEGbwx4BcGp6pvEdAh1JoC2CQGZdU6HbNP1v2p6P": "Temporal",
    "nozrhjhkCr3zXT3BiT4WCodYCUFeQvcdUkM7MqhKqge": "Temporal",
    "nozrwQtWhEdrA6W8dkbt9gnUaMs52PdAv5byipnadq3": "Temporal",
    "nozUacTVWub3cL4mJmGCYjKZTnE9RbdY5AP46iQgbPJ": "Temporal",
    "nozWCyTPppJjRuw2fpzDhhWbW355fzosWSzrrMYB1Qk": "Temporal",
    "nozWNju6dY353eMkMqURqwQEoM3SFgEKC6psLCSfUne": "Temporal",
    "nozxNBgWohjR75vdspfxR5H9ceC7XXH99xpxhVGt3Bb": "Temporal",
    "NexTbLoCkWykbLuB1NkjXgFWkX9oAtcoagQegygXXA2": "Next Block 1",
    "nextBLoCkPMgmG8ZgJtABeScP35qLa2AMCNKntAP7Xc": "Next Block 2",
    "NextbLoCkVtMGcV47JzewQdvBpLqT9TxQFozQkN98pE": "Next Block 3",
    "NEXTbLoCkB51HpLBLojQfpyVAMorm3zzKg7w9NFdqid": "Next Block 4",
    "NeXTBLoCKs9F1y5PJS9CKrFNNLU1keHW71rfh7KgA1X": "Next Block 5",
    "neXtBLock1LeC67jYd1QdAa32kbVeubsfPNTJC1V5At": "Next Block 6",
    "nEXTBLockYgngeRmRrjDV31mGSekVPqZoMGhQEZtPVG": "Next Block 7",
    "96gYZGLnJYVFmbjzopPSU6QiEV5fGqZNyN9nmNhvrZU5": "Jito1",
    "HFqU5x63VTqvQss8hp11i4wVV8bD44PvwucfZ2bU7gRe": "Jito2",
    "Cw8CFyM9FkoMi7K7Crf6HNQqf4uEMzpKw6QNghXLvLkY": "Jito3",
    "ADaUMid9yfUytqMBgopwjb2DTLSokTSzL1zt6iGPaS49": "Jito4",
    "DfXygSm4jCyNCybVYYK6DwvWqjKee8pbDmJGcLWNDXjh": "Jito5",
    "ADuUkR4vqLUMWXxW9gh6D6L8pMSawimctcNZ5pGwDcEt": "Jito6",
    "DttWaMuVvTiduZRnguLF7jNxTgiMBZ1hyAumKUiL2KRL": "Jito7",
    "3AVi9Tg9Uo68tJfuvoKvqKNWKkC5wPdSSdeBnizKZ6jT": "Jito8",
    "6fQaVhYZA4w3MBSXjJ81Vf6W1EDYeUPXpgVQ6UQyU1Av": "0slot",
    "4HiwLEP2Bzqj3hM2ENxJuzhcPCdsafwiet3oGkMkuQY4": "0slot",
    "7toBU3inhmrARGngC7z6SjyP85HgGMmCTEwGNRAcYnEK": "0slot",
    "8mR3wB1nh4D6J9RUCugxUpc6ya8w38LPxZ3ZjcBhgzws": "0slot",
    "6SiVU5WEwqfFapRuYCndomztEwDjvS5xgtEof3PLEGm9": "0slot",
    "TpdxgNJBWZRL8UXF5mrEsyWxDWx9HQexA9P1eTWQ42p": "0slot",
    "D8f3WkQu6dCF33cZxuAsrKHrGsqGP2yvAHf8mX6RXnwf": "0slot",
    "GQPFicsy3P3NXxB5piJohoxACqTvWE9fKpLgdsMduoHE": "0slot",
    "Ey2JEr8hDkgN8qKJGrLf2yFjRhW7rab99HVxwi5rcvJE": "0slot",
    "4iUgjMT8q2hNZnLuhpqZ1QtiV8deFPy2ajvvjEpKKgsS": "0slot",
    "3Rz8uD83QsU8wKvZbgWAPvCNDU6Fy8TSZTMcPm3RB6zt": "0slot",
    "FCjUJZ1qozm1e8romw216qyfQMaaWKxWsuySnumVCCNe": "0slot",
    "Cix2bHfqPcKcM233mzxbLk14kSggUUiz2A87fJtGivXr": "0slot",
    "ENxTEjSQ1YabmUpXAdCgevnHQ9MHdLv8tzFiuiYJqa13": "0slot",
    "J9BMEWFbCBEjtQ1fG5Lo9kouX1HfrKQxeUxetwXrifBw": "0slot",
    "6rYLG55Q9RpsPGvqdPNJs4z5WTxJVatMB8zV3WJhs5EK": "0slot",
    "Dz8rMcdokTLfbnNz2ZdYocZixgaA1TMqbA31xtwPgcxb": "0slot",
    "DiTmWENJsHQdawVUUKnUXkconcpW4Jv52TnMWhkncF6t": "0slot",
    "Gywj98ophM7GmkDdaWs4isqZnDdFCW7B46TXmKfvyqSm": "blockrazor",
    "astra9xWY93QyfG6yM8zwsKsRodscjQ2uU2HKNL5prk": "astralane",
    "astrazznxsGUhWShqgNtAdfrzP2G83DzcWVJDxwV9bF": "astralane",
    "FogxVNs6Mm2w9rnGL1vkARSwJxvLE8mujTv3LK8RnUhF": "fog",
    "ETWHee8fPo2S37cKmrYve1MD1teCqSkno2PudsSWqe2U": "ETW",
    "node1FdMPnJBN7QTuhzNw3VS823nxFuDTizrrbcEqzp": "node1"
}

class CopyWalletFinder:
    def __init__(self, rpcUrl: str):
        self.rpcUrl = rpcUrl
        self.session = cloudscraper.create_scraper(
            browser={'browser': 'chrome', 'platform': 'windows', 'mobile': False}
        )
        self.lock = threading.Lock()
        self._cache = {}
        self._cache_lock = threading.Lock()

    def randomiseRequest(self):
        # Create a new cloudscraper session for this request
        browsers = ['chrome', 'firefox']
        platforms = ['windows']
        
        browser_choice = random.choice(browsers)
        platform_choice = random.choice(platforms)
        
        self.sendRequest = cloudscraper.create_scraper(
            browser={'browser': browser_choice, 'platform': platform_choice, 'mobile': False}
        )
        
        # Set timeout
        self.sendRequest.timeout = 60

        try:
            self.user_agent = UserAgent().random
        except Exception:
            self.user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:82.0) Gecko/20100101 Firefox/82.0"

        self.headers = {
            'Host': 'gmgn.ai',
            'accept': 'application/json, text/plain, */*',
            'accept-language': 'fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7',
            'dnt': '1',
            'priority': 'u=1, i',
            'referer': 'https://gmgn.ai/?chain=sol',
            'user-agent': self.user_agent
        }

    def getLastBuys(self, walletAddress: str, num_buys_to_check: int):
        # Increase limit to get more history, adjust as needed
        url = f"https://gmgn.ai/vas/api/v1/wallet_activity/sol?type=buy&wallet={walletAddress}&limit=100&cost=10" 
        unique_token_buys = {}
        
        for attempt in range(3):
            self.randomiseRequest()
            try:
                response = self.sendRequest.get(url, timeout=15)
                response.raise_for_status()  # will raise if Cloudflare still blocks
                data = response.json()
                
                if not data or 'data' not in data or 'activities' not in data['data']:
                    print(f"Attempt {attempt+1}: Invalid or empty data received from gmgn.mobi API.")
                    continue

                activities = data['data']['activities']
                buys = [act for act in activities if act.get("event_type") == "buy" and act.get('token') and act['token'].get('address')]

                if not buys:
                    print(f"Attempt {attempt+1}: No buy events found for {walletAddress}")
                    continue # Try again

                # Group by token address and find the earliest (first) buy timestamp for each
                token_first_buy = {}
                for buy in sorted(buys, key=lambda x: x['timestamp']): # Sort by time ascending to find the first buy for each token
                    token_address = buy['token']['address']
                    if token_address not in token_first_buy:
                        token_first_buy[token_address] = {
                            'tx_hash': buy['tx_hash'],
                            'timestamp': buy['timestamp']
                        }
                
                # Sort tokens by the timestamp of their first buy (most recent first)
                # This gives us the most recent tokens that this wallet bought into first
                sorted_tokens = sorted(token_first_buy.items(), key=lambda item: item[1]['timestamp'], reverse=True)
                
                # Get the top N unique tokens based on num_buys_to_check
                # These are the N most recent first buys
                first_buys_info = []
                for token_address, buy_info in sorted_tokens[:num_buys_to_check]:
                    first_buys_info.append({
                        "contractAddress": token_address,
                        "transaction": buy_info['tx_hash'],
                        "timestamp": buy_info['timestamp'] 
                    })
                
                if len(first_buys_info) < num_buys_to_check:
                     print(f"Warning: Found only {len(first_buys_info)} unique first token buys for {walletAddress}.")

                return first_buys_info # Return list of dicts for the N most recent first buys

            except Exception as e:
                # Use repr(e) to safely format the exception message in the f-string
                print(f"Attempt {attempt+1} failed for getLastBuys for wallet {walletAddress}: {repr(e)}")
        
        print(f"Could not retrieve sufficient buy history for {walletAddress} after multiple attempts.")
        return [] # Return empty list if failed

    @lru_cache(maxsize=1000)
    def getBlockHash(self, transaction: str):
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getTransaction",
                "params": [
                    transaction,
                    {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0, "commitment": "confirmed"}
                ]
            }
            response = self.session.post(self.rpcUrl, json=payload, timeout=30)
            txData = response.json()
            
            if "error" in txData:
                print(f"Error fetching transaction {transaction}: {txData['error']}")
                return None, None
            if txData.get("result") is None:
                print(f"No result found for transaction {transaction}")
                return None, None
            if txData["result"].get('meta') is None or txData["result"]['meta'].get("err") is not None:
                print(f"Transaction {transaction} failed or has no metadata.")
                return None, txData
            
            if not checkTxIsBuy(txData):
                print(f"Transaction {transaction} is not a buy.")
                return None, txData

            return int(txData['result']['slot']), txData
        except Exception as e:
            print(f"General error fetching tx {transaction}: {repr(e)}")
            return None, None

    def getBlocksBatch(self, block_numbers: List[int]) -> Dict[int, Any]:
        try:
            batch_payload = []
            for i, block_num in enumerate(block_numbers):
                batch_payload.append({
                    "jsonrpc": "2.0",
                    "id": i + 1,
                    "method": "getBlock",
                    "params": [block_num, {
                        "encoding": "jsonParsed",
                        "maxSupportedTransactionVersion": 0,
                        "transactionDetails": "full",
                        "rewards": False
                    }]
                })

            response = self.session.post(self.rpcUrl, json=batch_payload, timeout=60)
            results = response.json()
            
            block_data = {}
            for result in results:
                if "error" in result:
                    print(f"Error fetching block: {result['error']}")
                    continue
                if result.get('result') is None:
                    continue
                block_data[result['id'] - 1] = result['result']
            
            return block_data
        except Exception as e:
            print(f"Error fetching batch of blocks: {repr(e)}")
            return {}

    def processBlocksBatch(self, block_numbers: List[int], target_wallet: str, mint_address: str, results_queue: Queue, main_block: int, master_tx_signature: str = None):
        block_data = self.getBlocksBatch(block_numbers)
        batch_results = []

        for block_idx, data in block_data.items():
            block_number = block_numbers[block_idx]
            if data is None or data.get('transactions') is None:
                continue

            transactions = data['transactions']
            block_results = []
            
            # For the same block as master wallet, find master transaction position
            master_tx_index = None
            if block_number == main_block and master_tx_signature:
                for idx, txn in enumerate(transactions):
                    tx_signature = txn.get("transaction", {}).get("signatures", [None])[0]
                    if tx_signature == master_tx_signature:
                        master_tx_index = idx
                        break

            for idx, txn in enumerate(transactions):
                # CRITICAL FIX: Skip transactions that come before the master wallet's transaction in the same block
                # This ensures we only identify true copy traders, not frontrunners or coincidental traders
                if block_number == main_block and master_tx_index is not None and idx <= master_tx_index:
                    continue
                
                # Early filtering based on signature
                signature = txn.get("transaction", {}).get("signatures", [None])[0]
                if not signature:
                    continue

                # Early filtering based on accounts and instructions
                accounts = txn.get("transaction", {}).get("message", {}).get("accountKeys", [])
                meta_data = txn.get("meta", {})
                instructions = txn.get("transaction", {}).get("message", {}).get("instructions", [])

                if not accounts or not meta_data or not instructions:
                    continue

                # Early filtering for mint address
                has_mint = False
                for instruction in instructions:
                    if isinstance(instruction.get("accounts"), list) and mint_address in instruction["accounts"]:
                        has_mint = True
                        break
                if not has_mint:
                    continue

                account_pubkeys = [account["pubkey"] if isinstance(account, dict) else account for account in accounts]
                signer_wallet = account_pubkeys[0]
                if signer_wallet == target_wallet:
                    continue
                
                #check if the trade uses WSOL instead of SOL
                is_wsol = False
                for instruction in instructions:
                    if "parsed" in instruction and isinstance(instruction["parsed"], dict) and instruction["parsed"].get("type") == "transfer":
                        info = instruction["parsed"].get("info", {})
                        if info.get("mint") == "So11111111111111111111111111111111111111112":
                            is_wsol = True
                            break
                

                #check if the trade uses WSOL instead of SOL
                is_wsol = False

                pre_token_balances = meta_data.get("preTokenBalances", [])
                pre_wsol_balances = {}
                for b in pre_token_balances or []:
                    if b.get("mint") != "So11111111111111111111111111111111111111112":
                        continue
                    owner = b.get("owner")
                    if owner is None:
                        continue
                    amt = b.get("uiTokenAmount", {}).get("uiAmount")
                    pre_wsol_balances[owner] = amt

                post_token_balances = meta_data.get("postTokenBalances", [])
                post_wsol_balances = {}
                for b in post_token_balances or []:
                    if b.get("mint") != "So11111111111111111111111111111111111111112":
                        continue
                    owner = b.get("owner")
                    if owner is None:
                        continue
                    amt = b.get("uiTokenAmount", {}).get("uiAmount")
                    post_wsol_balances[owner] = amt

                if len(pre_wsol_balances) > 0 or len(post_wsol_balances) > 0:
                    is_wsol = True

                 # calculate the wsol delta for each owner.  
                # If an owner spends all their WSOL on a memecoin, they will *not* appear in
                # the post-balances (delta = -pre); conversely, if they *receive* fresh WSOL
                # they may be missing from the pre-balances (delta = +post).
                wsol_deltas = []        # list of {"owner": str, "delta": float}
                if is_wsol:
                    # union of every account that shows up before *or* after
                    owners = set(pre_wsol_balances) | set(post_wsol_balances)

                    for owner in owners:
                        # gracefully handle missing / malformed amounts
                        pre_amt  = pre_wsol_balances.get(owner, 0) or 0
                        post_amt = post_wsol_balances.get(owner, 0) or 0
                        try:
                            pre_amt  = float(pre_amt)
                        except (TypeError, ValueError):
                            pre_amt = 0.0
                        try:
                            post_amt = float(post_amt)
                        except (TypeError, ValueError):
                            post_amt = 0.0

                        delta = abs(post_amt - pre_amt)
                        if delta != 0:                     # skip no-change entries
                            wsol_deltas.append({"owner": owner, "delta": delta})

                    buy_amount_sol = abs(max(wsol_deltas, key=lambda x: abs(x["delta"])).get("delta", 0)) if wsol_deltas else 0
                    if(buy_amount_sol < 0.05):
                        is_wsol = False
                    
                if not is_wsol:
                    # Process balances only if all previous checks passed
                    pre_balances_sol = meta_data.get("preBalances", [])
                    post_balances_sol = meta_data.get("postBalances", [])

                    
                    if len(pre_balances_sol) != len(post_balances_sol) or len(pre_balances_sol) != len(account_pubkeys):
                        continue
                        
                    sol_balance_changes = []
                    for pre, post in zip(pre_balances_sol, post_balances_sol):
                        sol_balance_changes.append(abs((post - pre) / 1e9))

                    buy_amount_sol = max(sol_balance_changes)
                    if(buy_amount_sol < 0.05):
                        continue
                
                # Check if it's a buy transaction
                if not checkTxIsBuy({"result": {"meta": meta_data}}):
                    continue
                
                # Extract bot info and fee data directly from this transaction
                botUsed = ""
                for instr in instructions:
                    if "programId" in instr and instr["programId"] in botAccounts:
                        botUsed = botAccounts[instr["programId"]]
                        break

                # Calculate fee info
                feePaidTo = {}
                feePaid = 0
                for instr in instructions:
                    if "parsed" in instr and isinstance(instr["parsed"], dict) and instr["parsed"].get("type") == "transfer":
                        info = instr["parsed"].get("info", {})
                        dest = info.get("destination")
                        lamports = int(info.get("lamports", 0))
                        if dest in feeWallets:
                            solAmount = lamports / 1_000_000_000
                            feePaidTo[feeWallets[dest]] = solAmount
                            feePaid += solAmount
                
                # Create transaction result object directly
                tx_result = {
                    "hash": signature,
                    "blockDelay": block_number - main_block,
                    "botUsed": botUsed,
                    "feePaidTo": feePaidTo,
                    "feePaid": f"{feePaid:.8f}",
                    "solAmountBought": buy_amount_sol
                }
                
                block_results.append((signer_wallet, signature, block_number, buy_amount_sol, tx_result))

            if block_results:
                batch_results.extend(block_results)

        if batch_results:
            results_queue.put(batch_results)

    def getPotentialCopyTraders(self, startBlock: int, target_wallet: str, mint_address: str, blockLimit: int, master_tx_signature: str = None):
        potentialTradersData = []
        results_queue = Queue()
        
        # Calculate optimal batch size and thread count
        batch_size = 10  # Fixed batch size instead of using rate_limiter.batch_size
        num_blocks = blockLimit + 1
        num_batches = (num_blocks + batch_size - 1) // batch_size
        max_workers = min(10, num_batches)  # Adjust based on number of batches
        
        # Create batches of block numbers
        block_batches = []
        for i in range(0, num_blocks, batch_size):
            batch = list(range(startBlock + i, min(startBlock + i + batch_size, startBlock + num_blocks)))
            block_batches.append(batch)
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = []
            for batch in block_batches:
                futures.append(
                    executor.submit(
                        self.processBlocksBatch,
                        batch,
                        target_wallet,
                        mint_address,
                        results_queue,
                        startBlock,  # Pass the startBlock as main_block parameter
                        master_tx_signature  # Pass the master transaction signature
                    )
                )
            
            # Wait for all futures to complete
            for future in futures:
                future.result()
            
            # Collect results from queue
            while not results_queue.empty():
                batch_results = results_queue.get()
                potentialTradersData.extend(batch_results)

        # Sort by block number
        potentialTradersData.sort(key=lambda x: x[2])
        return potentialTradersData

def processTransaction(finder: CopyWalletFinder, txSignature: str, mainBlock: int, wallet: str, solBought: float, tx_result=None): # Added tx_result parameter
    # If tx_result is provided, return it directly
    if tx_result:
        return tx_result
        
    # Legacy code for backward compatibility
    botUsed = botAccounts.get(wallet, "")
    feePaidTo, feePaid = {}, 0 # Initialize feePaid here
    blockInfo, txData = finder.getBlockHash(txSignature)

    # If getBlockHash returns None for blockInfo, it indicates Man issue (failed tx, not a buy, etc.)
    if blockInfo is None:
        # We might still have txData if the tx failed but wasn't a network error
        # You could potentially extract partial info here if needed, but safer to just return None
        print(f"Skipping processing for {txSignature} due to previous error or filter.")
        return None
        
    # Proceed only if blockInfo is valid
    # Check for bot usage using programId from instructions
    try:
        found_bot = False
        for instr in txData["result"]["transaction"]["message"]["instructions"]:
            if "programId" in instr and instr["programId"] in botAccounts:
                botUsed = botAccounts[instr["programId"]]
                found_bot = True
                break # Found the bot, no need to check further

        # Calculate Fee Info using the already fetched txData
        feePaidTo, feePaid = getFeeInfo(txData)
        
    except Exception as e:
        # Use repr(e) for safe formatting
        print(f"Error extracting details from tx {txSignature}: {repr(e)}")
        # Decide if you want to return None or continue with partial data
        return None # Safest to return None if details extraction fails

    blockDelay = blockInfo - mainBlock
    
    # Use the solBought value passed as argument
    return {
        "hash": txSignature,
        "blockDelay": blockDelay,
        "botUsed": botUsed,
        "feePaidTo": feePaidTo,
        "feePaid": f"{feePaid:.8f}",
        "solAmountBought": solBought # Use the passed value
    }

def main():
    # --- Configuration Loading ---
    try:
        with open('config.json') as f:
            config = json.load(f)
        rpcUrl = config['rpc_url']
        blockLimit = config['blockLimit']
        min_appearances_for_confirmation = config.get('minAppearances', 2)
        exclude_wallets = set(config.get('excludeWallets', []))  # Get excluded wallets as a set for faster lookups
        num_buys_to_check = config.get('numBuysToCheck', 3)  # Get number of buys to check
        wallet_batch_size = config.get('walletBatchSize', 3)  # Number of wallets to process concurrently
        
        # Load frontrun configuration
        frontrun_config = config.get('frontrunConfig', {})
        swap_amount = frontrun_config.get('swapAmount', 2.0)
        min_avg_copytrader_volume = frontrun_config.get('minAverageCopyTraderVolume', 2.0)
        max_tip_cap_for_bot_config = frontrun_config.get('maxTipCapForBotConfig', 0.1)
        max_acceptable_tip_to_include_wallet = frontrun_config.get('maxAcceptableTipToIncludeWallet', 0.15)
        min_confirmed_copytraders_required = frontrun_config.get('minConfirmedCopyTradersRequired', 2)
        min_preferred_bot_copytraders_required = frontrun_config.get('minPreferredBotCopyTradersRequired', 1)
        buy_tip_increment = frontrun_config.get('buyTipIncrement', 0.005)
        sell_tip = frontrun_config.get('sellTip', 0.004)
        dynamic_jito = frontrun_config.get('dynamicJito', 0)
        buy_slip_select = frontrun_config.get('buySlippageSelection', 'manual')
        buy_slip_val = frontrun_config.get('buySlippageValue', 10)
        sell_slip_select = frontrun_config.get('sellSlippageSelection', 'infinite')
        sell_slip_val = frontrun_config.get('sellSlippageValue', 50)
        
        # Low tip filter configuration
        low_tip_definition_threshold = frontrun_config.get('lowTipDefinitionThreshold', 0.01)  # Tips below this are considered "low tip"
        min_low_tip_trader_avg_volume = frontrun_config.get('minLowTipTraderAverageVolume', 1.0)  # Minimum average SOL bought by low-tip copytraders
        min_low_tip_trader_count_required = frontrun_config.get('minLowTipTraderCountRequired', 1)  # Minimum number of copytraders with tips under threshold
        
        # Define preferred bots for frontrunning
        preferred_bots = ["Bloom", "Cabal Bot", "Banana Gun", "Blood", "Trojan", "Mintech", "Lunar", "VisionAIO", "SharpAIO", "TradeWiz"]
        
    except FileNotFoundError:
        print("Error: config.json not found.")
        sys.exit(1)
    except KeyError as e:
        print(f"Error: Missing key '{e}' in config.json.")
        sys.exit(1)
    except json.JSONDecodeError:
        print("Error: config.json is not valid JSON.")
        sys.exit(1)

    # --- Wallet Loading ---
    target_wallets_file = 'wallets.txt'
    target_wallets = []
    try:
        with open(target_wallets_file, 'r') as f:
            target_wallets = [line.strip() for line in f if line.strip()]
        if not target_wallets:
            print(f"Error: {target_wallets_file} is empty or contains no valid wallet addresses.")
            sys.exit(1)
        print(f"Loaded {len(target_wallets)} target wallets from {target_wallets_file}.")
    except FileNotFoundError:
        print(f"Error: {target_wallets_file} not found. Please create it with one wallet address per line.")
        sys.exit(1)

    # --- Initialize Finder ---
    print_section_header("COPY TRADER WALLET ANALYZER")
    print_info(f"Loaded {len(target_wallets)} target wallets from {target_wallets_file}")
    print_info(f"Configuration: Block limit={blockLimit}, Min appearances={min_appearances_for_confirmation}")
    print_info(f"Batch processing: {wallet_batch_size} wallets per batch")
    print_info(f"Frontrun filters: Max acceptable tip={max_acceptable_tip_to_include_wallet} SOL, Min preferred bot copytraders={min_preferred_bot_copytraders_required}")
    print_info(f"Low tip filter: Definition threshold={low_tip_definition_threshold} SOL, Min avg volume={min_low_tip_trader_avg_volume} SOL, Min count={min_low_tip_trader_count_required}")
    print_info(f"Preferred bots: {', '.join(preferred_bots)}")
    
    finder = CopyWalletFinder(rpcUrl)
    bulk_results = {}
    failed_wallets = []

    # Create results directory if it doesn't exist
    if not os.path.exists('results'):
        os.makedirs('results')
        print_info("Created 'results' directory")

    # Initialize frontrun config file and valid wallets file
    frontrun_idx = 1
    config_filename = "results/frontrun_bot_config.txt"
    valid_wallets_filename = "results/valid_wallets.txt"
    print_info(f"Initializing output files:")
    print_info(f"  - Frontrun config: {config_filename}", indent=1)
    print_info(f"  - Valid wallets: {valid_wallets_filename}", indent=1)
    
    # Clear both files
    with open(config_filename, "w") as config_file:
        config_file.write("")  # Clear the file
    with open(valid_wallets_filename, "w") as wallets_file:
        wallets_file.write("")  # Clear the file

    # NEW: Track processed master wallets and their copytraders
    processed_master_wallets = set()  # Wallets that have been processed and found to be valid masters
    all_found_copytraders = set()  # All copytraders found across all processed master wallets
    master_to_copytraders = {}  # Map of master wallet -> set of their copytraders
    
    def remove_wallet_from_output_files(wallet_to_remove):
        """Remove a wallet from both output files if it exists"""
        try:
            # Remove from valid_wallets.txt
            if os.path.exists(valid_wallets_filename):
                with open(valid_wallets_filename, 'r') as f:
                    lines = f.readlines()
                
                updated_lines = [line for line in lines if line.strip() != wallet_to_remove]
                
                if len(updated_lines) != len(lines):
                    with open(valid_wallets_filename, 'w') as f:
                        f.writelines(updated_lines)
                    print_warning(f"Removed {wallet_to_remove} from valid wallets file")
            
            # Remove from frontrun_bot_config.txt  
            if os.path.exists(config_filename):
                with open(config_filename, 'r') as f:
                    lines = f.readlines()
                
                updated_lines = [line for line in lines if not line.startswith(wallet_to_remove + ',')]
                
                if len(updated_lines) != len(lines):
                    with open(config_filename, 'w') as f:
                        f.writelines(updated_lines)
                    print_warning(f"Removed {wallet_to_remove} from frontrun config file")
                        
        except Exception as e:
            print_error(f"Error removing {wallet_to_remove} from output files: {repr(e)}")

    def is_wallet_copytrader_of_processed_masters(wallet_address):
        """Check if the wallet address is a copytrader of any previously processed master wallet"""
        return wallet_address in all_found_copytraders
    
    def get_master_wallet_for_copytrader(copytrader_address):
        """Find which master wallet this copytrader belongs to"""
        for master, copytraders in master_to_copytraders.items():
            if copytrader_address in copytraders:
                return master
        return None

    # Function to process a single wallet
    def process_wallet(wallet_data):
        wallet_index, walletAddress = wallet_data
        
        # NEW: Check if this wallet is a copytrader of a previously processed master wallet
        if is_wallet_copytrader_of_processed_masters(walletAddress):
            master_wallet = get_master_wallet_for_copytrader(walletAddress)
            print_warning(f"Skipping {walletAddress}: It's a copytrader of previously processed master wallet {master_wallet}")
            
            # Remove from output files if it was already added
            remove_wallet_from_output_files(walletAddress)
            
            return {"status": "Skipped", "reason": f"Copytrader of {master_wallet}"}, None
        
        wallet_result = {}
        print_wallet_header(wallet_index + 1, len(target_wallets), walletAddress)
        
        try:
            # Get last unique buy events for the current wallet
            last_buys = finder.getLastBuys(walletAddress, num_buys_to_check)
            if not last_buys:
                print_warning(f"Could not retrieve recent buy transactions for {walletAddress}. Skipping.")
                return None, walletAddress
                
            print_info(f"Analyzing last {len(last_buys)} unique token buys for target wallet {walletAddress}...")

            all_potential_traders_by_buy = {} # {buy_index: {trader_addr: result_dict}}
            trader_appearances = {} # {trader_addr: count}
            processed_traders_details = {} # {trader_addr: [result_dict_buy1, ...]}
            main_buy_data = [] # Store details of the main buys analyzed for *this* wallet

            # --- Loop through the last buys for this wallet ---
            for i, buy_info in enumerate(last_buys):
                transaction = buy_info['transaction']
                contractAddress = buy_info['contractAddress']
                print_step(i+1, len(last_buys), f"Analyzing Buy {i+1}/{len(last_buys)}: Token {shorten(contractAddress)}, Tx {shorten(transaction)}")

                mainBlock, txData = finder.getBlockHash(transaction)
                if mainBlock is None:
                    print_warning(f"Skipping Buy {i+1}: Main transaction {transaction} failed, wasn't a buy, or details couldn't be fetched.")
                    main_buy_data.append({
                        "index": i,
                        "contractAddress": contractAddress,
                        "mainTransaction": transaction,
                        "status": "Failed/Skipped",
                        "mainBlock": None,
                        "mainSolBought": None
                    })
                    continue # Skip to the next buy event

                mainSolBought = getSolAmountBought(txData) 
                print_info(f"Main Tx Block: {mainBlock}, SOL Bought: {mainSolBought:.8f}")
                main_buy_data.append({
                     "index": i,
                     "contractAddress": contractAddress,
                     "mainTransaction": transaction,
                     "status": "Processed",
                     "mainBlock": mainBlock,
                     "mainSolBought": mainSolBought
                })

                potentialTraders = finder.getPotentialCopyTraders(mainBlock, walletAddress, contractAddress, blockLimit, transaction)
                print_info(f"Found {len(potentialTraders)} potential traders for this buy.")
                
                all_potential_traders_by_buy[i] = {}

                for trader_data in potentialTraders:
                    # Check if trader_data has 5 elements (includes tx_result)
                    if len(trader_data) == 5:
                        trader, txSig, contestantBlock, sol_spent, tx_result = trader_data
                        result = processTransaction(finder, txSig, mainBlock, trader, sol_spent, tx_result)
                    else:
                        trader, txSig, contestantBlock, sol_spent = trader_data
                        result = processTransaction(finder, txSig, mainBlock, trader, sol_spent)
                    
                    if not result:
                        continue 

                    all_potential_traders_by_buy[i][trader] = result
                    trader_appearances[trader] = trader_appearances.get(trader, 0) + 1
                    if trader not in processed_traders_details:
                        processed_traders_details[trader] = []
                    processed_traders_details[trader].append(result)

            # --- Identify Confirmed Copy Traders for this wallet ---
            excluded_bots = ["Axiom", "Photon", "Hog"]
            
            # First, identify traders using excluded bots
            traders_with_excluded_bots = set()
            for trader, results_list in processed_traders_details.items():
                bot_usage = {}
                for res in results_list:
                    bot_used = res.get('botUsed', '')
                    if bot_used:
                        bot_usage[bot_used] = bot_usage.get(bot_used, 0) + 1
                        
                if bot_usage:
                    main_bot = max(bot_usage.items(), key=lambda x: x[1])[0]
                    if main_bot in excluded_bots:
                        traders_with_excluded_bots.add(trader)
                        print_warning(f"Excluding trader {trader} as copytrader (uses {main_bot} bot)")
            
            # Identify traders with same uncommon tip amounts
            tip_amount_to_traders = {}
            standard_tips = [0.01, 0.001]
            
            for trader, results_list in processed_traders_details.items():
                # Skip if already excluded due to bot type
                if trader in traders_with_excluded_bots:
                    continue
                    
                highest_tip = 0.0
                for res in results_list:
                    try:
                        fee_str = res.get('feePaid', '0.0')
                        fee_value = float(fee_str.split()[0]) if isinstance(fee_str, str) and ' ' in fee_str else float(fee_str)
                        highest_tip = max(highest_tip, fee_value)
                    except (ValueError, TypeError):
                        continue
                
                # Only track non-standard tip amounts
                if highest_tip > 0 and highest_tip not in standard_tips:
                    tip_value = round(highest_tip, 8)  # Round to 8 decimal places to handle floating point comparison
                    if tip_value not in tip_amount_to_traders:
                        tip_amount_to_traders[tip_value] = []
                    tip_amount_to_traders[tip_value].append(trader)
            
            # Exclude traders that use same uncommon tip amount when there are more than 2
            traders_with_shared_uncommon_tips = set()
            for tip_amount, traders_list in tip_amount_to_traders.items():
                if len(traders_list) > 2:
                    print_warning(f"Found {len(traders_list)} traders using the same uncommon tip amount {tip_amount:.8f} SOL. Excluding them as potential related wallets.")
                    traders_with_shared_uncommon_tips.update(traders_list)
            
            confirmed_traders = {
                trader for trader, count in trader_appearances.items() 
                if count >= min_appearances_for_confirmation and 
                trader not in exclude_wallets and  # Exclude specified wallets
                trader not in traders_with_excluded_bots and  # Exclude traders using excluded bots
                trader not in traders_with_shared_uncommon_tips  # Exclude traders using same uncommon tip
            }
            print_success(f"\n--- Analysis Complete for {walletAddress} ---")
            processed_buy_events_count = sum(1 for buy in main_buy_data if buy['status'] == "Processed")
            print_info(f"Found {len(confirmed_traders)} confirmed copy traders (appeared in >= {min_appearances_for_confirmation} of the last {processed_buy_events_count} processed buys)." if processed_buy_events_count > 0 else "No buys processed successfully.")

            if not confirmed_traders:
                print_warning("No traders met the confirmation criteria for this wallet.")

            # --- Calculate Summary Statistics for Confirmed Traders for this wallet ---
            confirmed_trader_summary = {}
            total_sol_bought_by_confirmed_per_buy = [] 

            for trader in confirmed_traders:
                if trader in exclude_wallets:  # Skip excluded wallets
                    continue
                highest_tip = 0.0
                trader_results = processed_traders_details.get(trader, [])
                # Track bot usage frequency
                bot_usage = {}
                for res in trader_results:
                    try:
                        fee_str = res.get('feePaid', '0.0')
                        fee_value = float(fee_str.split()[0]) if isinstance(fee_str, str) and ' ' in fee_str else float(fee_str)
                        highest_tip = max(highest_tip, fee_value)
                        # Track bot usage
                        bot_used = res.get('botUsed', '')
                        if bot_used:
                            bot_usage[bot_used] = bot_usage.get(bot_used, 0) + 1
                    except ValueError:
                         print_warning(f"Warning: Could not parse feePaid '{res.get('feePaid')}' for trader {trader}, tx {res.get('hash')}")
                         continue 
                
                # Find most frequently used bot
                main_bot = max(bot_usage.items(), key=lambda x: x[1])[0] if bot_usage else "Unknown"
                confirmed_trader_summary[trader] = {
                    'highest_tip_sol': highest_tip,
                    'main_bot': main_bot
                }
                
            num_processed_buys = 0
            for i, buy_event_data in enumerate(main_buy_data):
                if buy_event_data['status'] != "Processed":
                    continue 
                num_processed_buys += 1
                current_buy_confirmed_volume = 0.0
                potential_traders_this_buy = all_potential_traders_by_buy.get(i, {})
                for trader, result in potential_traders_this_buy.items():
                    if trader in confirmed_traders:
                         current_buy_confirmed_volume += result.get('solAmountBought', 0.0)
                total_sol_bought_by_confirmed_per_buy.append(current_buy_confirmed_volume)

            average_total_sol_bought = 0.0
            if num_processed_buys > 0:
                average_total_sol_bought = sum(total_sol_bought_by_confirmed_per_buy) / num_processed_buys
            elif confirmed_traders: # Only warn if confirmed traders were found but no buys processed
                print_warning("Warning: Confirmed traders found, but no main buy events were successfully processed to calculate average volume.")

            # --- Store results for this wallet ---
            wallet_result = {
                "analysisConfig": {
                    "blockLimit": blockLimit,
                    "minAppearancesForConfirmation": min_appearances_for_confirmation,
                    "analyzedBuyEvents": len(main_buy_data),
                     "processedBuyEvents": num_processed_buys
                },
                "mainBuysAnalyzed": main_buy_data, 
                "summary": {
                    "confirmedTraderCount": len(confirmed_traders),
                    "averageTotalSOLBoughtByConfirmed": f"{average_total_sol_bought:.8f}",
                     "confirmedTradersDetails": confirmed_trader_summary 
                },
                "allPotentialTradersFound": processed_traders_details 
            }

            # --- Console Output for current wallet ---
            print_success(f"Analysis Complete for {walletAddress}")
            print_info(f"Confirmed Copy Traders (>= {min_appearances_for_confirmation} appearances): {len(confirmed_traders)}")
            print_info(f"Average Total SOL Bought by Confirmed Traders per Event: {average_total_sol_bought:.8f} SOL")
            
            if confirmed_traders:
                headers = ["Trader", "Appearances", "Highest Tip (SOL)", "Main Bot Used"]
                rows = []
                sorted_confirmed_traders = sorted(list(confirmed_traders))
                for trader in sorted_confirmed_traders:
                    appearances = trader_appearances.get(trader, 0)
                    highest_tip = confirmed_trader_summary.get(trader, {}).get('highest_tip_sol', 0.0)
                    main_bot = confirmed_trader_summary.get(trader, {}).get('main_bot', 'Unknown')
                    rows.append([
                        trader,
                        str(appearances),
                        f"{highest_tip:.8f}",
                        main_bot
                    ])
                print_summary_table(headers, rows, "Confirmed Copy Traders Details")
            else:
                print_warning("No confirmed traders identified for this wallet")

            # --- Generate Frontrunning Bot Configuration for this wallet ---
            summary = wallet_result.get("summary", {})
            confirmed_traders_details = summary.get("confirmedTradersDetails", {})
            confirmed_count = summary.get("confirmedTraderCount", 0)
            
            try:
                avg_volume_str = summary.get("averageTotalSOLBoughtByConfirmed", "0.0")
                avg_volume = float(avg_volume_str)
            except ValueError:
                print_warning(f"Warning: Could not parse average volume '{avg_volume_str}' for {walletAddress}. Skipping config generation.")
                return wallet_result, None

            # Filter 1: Confirmed count > min_confirmed_copytraders_required
            if confirmed_count < min_confirmed_copytraders_required:
                print_warning(f"Skipping {walletAddress}: Confirmed count ({confirmed_count}) < {min_confirmed_copytraders_required}")
                return wallet_result, None

            # Filter 2: Average Volume > min_avg_copytrader_volume
            if avg_volume <= min_avg_copytrader_volume:
                print_warning(f"Skipping {walletAddress}: Average volume ({avg_volume:.2f} SOL) <= {min_avg_copytrader_volume} SOL")
                return wallet_result, None
                
            # Filter 3: Exclude wallets where all traders are using Axiom, Photon, or Hog as main bot
            excluded_bots = ["Axiom", "Photon", "Hog"]
            all_using_excluded_bots = True
            if confirmed_traders_details:
                for trader, details in confirmed_traders_details.items():
                    main_bot = details.get('main_bot', '')
                    if main_bot not in excluded_bots:
                        all_using_excluded_bots = False
                        break
                
                if all_using_excluded_bots:
                    print_warning(f"Skipping {walletAddress}: All confirmed traders are using excluded bots (Axiom, Photon, or Hog)")
                    return wallet_result, None
                    
            # Calculate overall max tip among ALL traders (not just confirmed ones)
            overall_max_tip = 0.0
            if processed_traders_details: # Check if the dictionary is not empty
                 try:
                     # Find the maximum tip across all potential traders
                     all_trader_tips = []
                     for trader, trader_results in processed_traders_details.items():
                         highest_tip_for_trader = 0.0
                         for res in trader_results:
                             try:
                                 fee_str = res.get('feePaid', '0.0')
                                 fee_value = float(fee_str.split()[0]) if isinstance(fee_str, str) and ' ' in fee_str else float(fee_str)
                                 highest_tip_for_trader = max(highest_tip_for_trader, fee_value)
                             except (ValueError, TypeError):
                                 continue
                         all_trader_tips.append(highest_tip_for_trader)
                     
                     # Find the maximum tip across all traders
                     overall_max_tip = max(all_trader_tips) if all_trader_tips else 0.0
                     
                     # Check if all traders are using the same bot and same highest tip
                     all_tips = [details.get('highest_tip_sol', 0.0) for details in confirmed_traders_details.values()]
                     all_bots = [details.get('main_bot', '') for details in confirmed_traders_details.values()]
                     
                     # Check for same tip across all traders (excluding standard values)
                     if len(set(all_tips)) == 1 and len(all_tips) > 1:
                         single_tip = all_tips[0]
                         # Standard legitimate tip values that are commonly used
                         standard_tips = [0.01, 0.02, 0.001]
                         
                         # If all traders pay the same non-standard tip, this is suspicious
                         if single_tip not in standard_tips and single_tip > 0.0:
                             print_warning(f"Skipping {walletAddress}: All {len(all_tips)} confirmed traders are using the same non-standard tip amount ({single_tip:.8f} SOL)")
                             return wallet_result, None
                     
                     # Check if all traders use the same bot and tip
                     if len(set(all_tips)) == 1 and len(set(all_bots)) == 1 and len(all_tips) > 1:
                         print_warning(f"Skipping {walletAddress}: All {len(all_tips)} confirmed traders are using the same bot ({all_bots[0]}) and same tip ({all_tips[0]:.8f} SOL)")
                         return wallet_result, None
                 except Exception as e:
                      print_warning(f"Warning: Error calculating max tip for {walletAddress}: {e}. Skipping config generation.")
                      return wallet_result, None # Skip if there's an issue finding the max tip
            
            # Check if max tip exceeds the threshold (exclude wallet if it does)
            if overall_max_tip > max_acceptable_tip_to_include_wallet:
                print_warning(f"Skipping {walletAddress}: Max tip ({overall_max_tip:.8f} SOL) exceeds threshold ({max_acceptable_tip_to_include_wallet} SOL)")
                return wallet_result, None
            
            # Check minimum preferred bot traders requirement
            preferred_bot_count = 0
            if confirmed_traders_details:
                for trader, details in confirmed_traders_details.items():
                    main_bot = details.get('main_bot', '')
                    if main_bot in preferred_bots:
                        preferred_bot_count += 1
                        
            if preferred_bot_count < min_preferred_bot_copytraders_required:
                print_warning(f"Skipping {walletAddress}: Only {preferred_bot_count} traders using preferred bots (minimum required: {min_preferred_bot_copytraders_required})")
                return wallet_result, None

            # Filter 5: Check count and average SOL bought by low-tip copytraders
            # First, identify which traders are low-tip
            low_tip_traders_set = set()
            if confirmed_traders_details:
                for trader, details in confirmed_traders_details.items():
                    highest_tip = details.get('highest_tip_sol', 0.0)
                    if highest_tip < low_tip_definition_threshold:
                        low_tip_traders_set.add(trader)
                
                # Check if we have enough low-tip traders
                low_tip_count = len(low_tip_traders_set)
                if low_tip_count < min_low_tip_trader_count_required:
                    print_warning(f"Skipping {walletAddress}: Only {low_tip_count} low-tip traders (< {low_tip_definition_threshold} SOL tip), need at least {min_low_tip_trader_count_required}")
                    return wallet_result, None
                
                # Calculate average volume using the same method as confirmed traders
                # For each buy event, sum SOL bought by low-tip traders, then average across events
                total_sol_bought_by_low_tip_per_buy = []
                for i, buy_event_data in enumerate(main_buy_data):
                    if buy_event_data['status'] != "Processed":
                        continue
                    current_buy_low_tip_volume = 0.0
                    potential_traders_this_buy = all_potential_traders_by_buy.get(i, {})
                    for trader, result in potential_traders_this_buy.items():
                        if trader in low_tip_traders_set:
                            current_buy_low_tip_volume += result.get('solAmountBought', 0.0)
                    total_sol_bought_by_low_tip_per_buy.append(current_buy_low_tip_volume)
                
                # Calculate average low-tip volume (same method as confirmed traders)
                avg_low_tip_volume = 0.0
                if total_sol_bought_by_low_tip_per_buy:
                    avg_low_tip_volume = sum(total_sol_bought_by_low_tip_per_buy) / len(total_sol_bought_by_low_tip_per_buy)
                
                # Check average volume of low-tip traders
                if avg_low_tip_volume < min_low_tip_trader_avg_volume:
                    print_warning(f"Skipping {walletAddress}: Average SOL bought by low-tip traders ({avg_low_tip_volume:.4f} SOL) < {min_low_tip_trader_avg_volume} SOL")
                    return wallet_result, None
                else:
                    print_info(f"Low-tip traders filter passed: {low_tip_count} traders (tips < {low_tip_definition_threshold} SOL), avg volume {avg_low_tip_volume:.4f} SOL")

            # Cap the tip at max_tip_cap_for_bot_config instead of excluding the wallet
            if overall_max_tip > max_tip_cap_for_bot_config:
                print_warning(f"Note: Capping tip for {walletAddress} from {overall_max_tip:.8f} SOL to {max_tip_cap_for_bot_config} SOL")
                overall_max_tip = max_tip_cap_for_bot_config

            # --- Wallet is valid for frontrunning ---
            print_success(f"Found valid wallet for frontrunning: {walletAddress} (Avg Vol: {avg_volume:.4f}, Max Tip: {overall_max_tip:.8f})")

            # Calculate frontrun buy tip
            # Ensure tip has sufficient precision
            buy_tip = round(overall_max_tip + buy_tip_increment, 8) 

            # NEW: Track this wallet as a processed master wallet and store its copytraders
            master_to_copytraders[walletAddress] = confirmed_traders
            all_found_copytraders.update(confirmed_traders)
            processed_master_wallets.add(walletAddress)
            
            print_info(f"Added {len(confirmed_traders)} copytraders to exclusion list for future processing")

            return wallet_result, (walletAddress, buy_tip)
        
        except Exception as e:
            # Use repr(e) for safe formatting
            print_error(f"!!!! An unexpected error occurred while processing wallet {walletAddress}: {repr(e)} !!!!")
            import traceback
            traceback.print_exc() # Print detailed traceback for debugging
            return {"status": "Error", "error_message": str(e)}, None

    # Process wallets in batches
    wallet_results = {}
    valid_wallet_configs = []
    processed_wallets = 0
    
    # Create batches of wallets to process concurrently
    wallet_batches = []
    for i in range(0, len(target_wallets), wallet_batch_size):
        batch = [(i+j, target_wallets[i+j]) for j in range(min(wallet_batch_size, len(target_wallets) - i))]
        wallet_batches.append(batch)
    
    total_batches = len(wallet_batches)
    print_section_header(f"Starting Processing: {len(target_wallets)} wallets in {total_batches} batches")
    with open(config_filename, "a") as config_file:
        config_headers = 'address,copy_buy,inverse_trading,buy_delay,copy_sell,pumpfun,pumpfun_amm,meteora_dammv2,meteora_dlmm,meteora_dyn,raydium_camm,raydium_cpmm,raydium_launchpad,moonshot,buy_amount,buy_fee_selection,buy_fee,sell_fee_selection,sell_fee,buy_slippage_selection,buy_slippage,sell_slippage_selection,sell_slippage,min_delay_buy_selection,min_delay_buy,max_delay_buy_selection,max_delay_buy,max_block_selection,max_block,max_block_sell_selection,max_block_sell,copy_percentage_selection,copy_percentage,jito_buy_tip,jito_sell_tip,nextblock_buy_tip,nextblock_sell_tip,temporal_buy_tip,temporal_sell_tip,bloxroute_buy_tip,bloxroute_sell_tip,slot_buy_tip,slot_sell_tip,astralane_buy_tip,astralane_sell_tip,blockrazor_buy_tip,blockrazor_sell_tip,buy_limit,min_bonding_curve_selection,min_bonding_curve,max_bonding_curve_selection,max_bonding_curve,min_market_cap_selection,min_market_cap,max_market_cap_selection,max_market_cap,min_buy_amount_selection,min_buy_amount,max_buy_amount_selection,max_buy_amount,percentage_to_buy_sol_limit_selection,percentage_to_buy_sol_limit,max_supply_selection,max_supply,max_sol_diff_selection,max_sol_difference,consec_losses_selection,consec_losses_enabled,consec_losses_max_hits,consec_losses_threshold,pumpfun_slippage,pumpfun_amm_slippage,raydium_camm_slippage,raydium_cpmm_slippage,raydium_launchpad_slippage,meteora_dyn_slippage,meteora_dammv2_slippage,meteora_dlmm_slippage,blacklist_public_key,tpsl_preset'
        config_file.write(config_headers + "\n")
    # Process each batch
    for batch_idx, wallet_batch in enumerate(wallet_batches):
        print_section_header(f"Processing Wallet Batch {batch_idx + 1}/{total_batches}")
        
        # Process wallets in this batch concurrently
        batch_results = []
        with ThreadPoolExecutor(max_workers=wallet_batch_size) as executor:
            future_to_wallet = {executor.submit(process_wallet, wallet_data): wallet_data for wallet_data in wallet_batch}
            for future in future_to_wallet:
                wallet_data = future_to_wallet[future]
                processed_wallets += 1
                
                # Update progress
                print_progress_bar(processed_wallets, len(target_wallets), 
                                 prefix=f'Overall Progress ({processed_wallets}/{len(target_wallets)})', 
                                 suffix=f'Wallets Processed')
                
                try:
                    result, valid_wallet_info = future.result()
                    if result:
                        wallet_results[wallet_data[1]] = result
                    if valid_wallet_info:
                        if isinstance(valid_wallet_info, tuple):
                            # Extract wallet address and buy tip
                            wallet_address, buy_tip = valid_wallet_info
                            valid_wallet_configs.append(valid_wallet_info)
                            
                            # Write to valid_wallets.txt immediately
                            try:
                                with open(valid_wallets_filename, "a") as wallets_file:
                                    wallets_file.write(f"{wallet_address}\n")
                                print_success(f"Added {wallet_address} to valid wallets list")
                            except Exception as e:
                                print_error(f"Error writing to valid wallets file: {repr(e)}")
                            
                            # Write to frontrun_bot_config.txt immediately
                            try:
                                with open(config_filename, "a") as config_file:
                                    config_lines = [
                                        f'"copy_trade_wallet{frontrun_idx}": "{wallet_address}",',
                                        f'"amount_to_swap{frontrun_idx}": {swap_amount},',
                                        f'"dynamic_jito_buy{frontrun_idx}": {dynamic_jito},',
                                        f'"tip_amount{frontrun_idx}": {buy_tip},',  # Jito Buy Tip
                                        f'"dynamic_jito_sell{frontrun_idx}": {dynamic_jito},',
                                        f'"tip_amount_sell{frontrun_idx}": {sell_tip},', # Jito Sell Tip
                                        f'"nextblock_tip_amount{frontrun_idx}": {buy_tip},', # NextBlock Buy Tip
                                        f'"nextblock_tip_amount_sell{frontrun_idx}": {sell_tip},', # NextBlock Sell Tip
                                        f'"slot_tip_amount{frontrun_idx}": {buy_tip},', # Slot Buy Tip
                                        f'"slot_tip_amount_sell{frontrun_idx}": {sell_tip},', # Slot Sell Tip
                                        f'"buy_slippage_selection{frontrun_idx}": "{buy_slip_select}",',
                                        f'"buy_slippage{frontrun_idx}": {buy_slip_val},',
                                        f'"sell_slippage_selection{frontrun_idx}": "{sell_slip_select}",',
                                        f'"sell_slippage{frontrun_idx}": {sell_slip_val},'
                                    ]
                                    config_line = f'{wallet_address},TRUE,FALSE,0,TRUE,TRUE,TRUE,FALSE,FALSE,FALSE,TRUE,TRUE,TRUE,FALSE,{swap_amount},preset,0.0001,preset,0.0001,preset,15,preset,100,preset,0,preset,0,preset,1,preset,3,preset,0,{buy_tip},0.002,{buy_tip},0.002,{buy_tip},0.002,{buy_tip},0.002,{buy_tip},0.002,{buy_tip},0.002,{buy_tip},0.002,1,preset,0,preset,0,preset,0,preset,0,preset,0,preset,1000,preset,0,preset,0,preset,0,preset,TRUE,2,4,12,9,9,9,12,12,12,12,,PRESET'
                                    config_file.write(config_line + "\n")
                                print_success(f"Added configuration for {wallet_address} to frontrun config (index: {frontrun_idx})")
                                frontrun_idx += 1  # Increment for the next valid wallet
                            except Exception as e:
                                print_error(f"Error writing to frontrun config file: {repr(e)}")
                        else:
                            failed_wallets.append(valid_wallet_info)
                except Exception as e:
                    print_error(f"Error processing wallet {wallet_data[1]}: {repr(e)}")
                    failed_wallets.append(wallet_data[1])
    
    # Final summary with progress completion
    print_progress_bar(len(target_wallets), len(target_wallets), 
                      prefix=f'Overall Progress ({len(target_wallets)}/{len(target_wallets)})', 
                      suffix='Complete!')
    
    # Show final statistics
    success_count = len([w for w in wallet_results.values() if w.get("status") not in ["Error", "Skipped"]])
    error_count = len([w for w in wallet_results.values() if w.get("status") == "Error"]) + len(failed_wallets)
    skipped_copytrader_count = len([w for w in wallet_results.values() if w.get("status") == "Skipped"])
    valid_count = len(valid_wallet_configs)
    
    print_section_header("FINAL RESULTS SUMMARY")
    stats_headers = ["Metric", "Count", "Percentage"]
    stats_rows = [
        ["Total Wallets", str(len(target_wallets)), "100.0%"],
        ["Successfully Processed", str(success_count), f"{(success_count/len(target_wallets)*100):.1f}%"],
        ["Skipped (Copytraders)", str(skipped_copytrader_count), f"{(skipped_copytrader_count/len(target_wallets)*100):.1f}%"],
        ["Failed Processing", str(error_count), f"{(error_count/len(target_wallets)*100):.1f}%"],
        ["Valid for Frontrunning", str(valid_count), f"{(valid_count/len(target_wallets)*100):.1f}%"]
    ]
    print_summary_table(stats_headers, stats_rows, "Processing Statistics")
    
    # Additional summary for copytrader filtering
    if skipped_copytrader_count > 0:
        print_section_header("COPYTRADER FILTERING RESULTS")
        print_success(f"Filtered out {skipped_copytrader_count} wallets that were copytraders of other master wallets")
        print_info(f"Total unique copytraders identified across all master wallets: {len(all_found_copytraders)}")
        print_info(f"Master wallets processed successfully: {len(processed_master_wallets)}")
        
        # Show master-to-copytrader mapping
        if master_to_copytraders:
            master_headers = ["Master Wallet", "Copytraders Found", "Sample Copytraders"]
            master_rows = []
            for master, copytraders in master_to_copytraders.items():
                sample_copytraders = ", ".join(list(copytraders)[:3])
                if len(copytraders) > 3:
                    sample_copytraders += f" (+{len(copytraders)-3} more)"
                master_rows.append([
                    master,
                    str(len(copytraders)),
                    sample_copytraders
                ])
            print_summary_table(master_headers, master_rows, "Master Wallets and Their Copytraders")
    
    if valid_count > 0:
        print_success(f"Found {valid_count} valid master wallets for frontrunning out of {len(target_wallets)} total wallets!")
    else:
        print_warning("No valid master wallets found for frontrunning.")

    # --- Generate Consolidated Outputs (JSON, CSV) ---
    print_section_header("Saving Results")
    if failed_wallets:
        print_warning(f"Processing failed for {len(failed_wallets)} wallets: {', '.join(failed_wallets)}")

    if not wallet_results:
        print_error("No wallets were processed successfully.")
        sys.exit(0)

    # JSON Output (One file for all wallets)
    json_filename = f"results/bulk_copytrader_analysis.json"
    try:
        with open(json_filename, "w") as outfile:
            json.dump(wallet_results, outfile, indent=4)
        print_success(f"\nConsolidated JSON analysis saved to: {json_filename}")
    except Exception as e:
        # Use repr(e) for safe formatting
        print_error(f"Error saving consolidated JSON file: {repr(e)}")

    # CSV Output (One file for all wallets)
    csv_filename = f"results/bulk_copytrader_transactions.csv"
    try:
        with open(csv_filename, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            # Add 'TargetWallet' column
            writer.writerow([
                "TargetWallet", "Trader", "TxSignature", "TargetBuyIndex", "TargetToken", "TargetTx", 
                "BlockDelay", "BotUsed", "FeePaidTo (JSON)", "Total Fee Paid (SOL)", 
                "SOL Bought", "Profit/PNL", "IsConfirmedCopytrader" 
            ])
            
            # Iterate through each successfully processed wallet in bulk_results
            for target_wallet, wallet_data in wallet_results.items():
                 # Skip wallets that had processing errors
                 if wallet_data.get("status") == "Error":
                      continue 
                      
                 # Get necessary data for this wallet
                 processed_traders = wallet_data.get('allPotentialTradersFound', {})
                 main_buys = wallet_data.get('mainBuysAnalyzed', [])
                 confirmed_traders_set = set(wallet_data.get('summary', {}).get('confirmedTradersDetails', {}).keys())
                 
                 # Iterate through all processed traders and their transactions for the current target_wallet
                 for trader, results_list in processed_traders.items():
                     is_confirmed = trader in confirmed_traders_set
                     for result in results_list:
                         # Get the first processed contract address for PNL attempt
                         profitPNL = "N/A"
                              
                         # Get other data from the result dict
                         tx_sig = result.get("hash", "N/A")
                         block_delay = result.get("blockDelay", "N/A")
                         bot_used = result.get("botUsed", "N/A")
                         fee_paid_to = result.get("feePaidTo", {})                         
                         fee_paid = result.get("feePaid", "N/A")
                         sol_bought = result.get("solAmountBought", 0.0)

                         writer.writerow([
                             target_wallet,
                             trader,
                             tx_sig,
                             "N/A", # TargetBuyIndex
                             "N/A", # TargetToken
                             "N/A", # TargetTx
                             block_delay,
                             bot_used,
                             json.dumps(fee_paid_to), 
                             fee_paid, 
                             f"{sol_bought:.8f}", 
                             profitPNL,
                             is_confirmed 
                         ])
        print_success(f"Consolidated CSV transaction data saved to: {csv_filename}")
    except Exception as e:
         # Use repr(e) for safe formatting
         print_error(f"Error saving consolidated CSV file: {repr(e)}")
         import traceback
         traceback.print_exc()

    print_section_header("ANALYSIS COMPLETE")
    print_success("All files saved successfully!")
    print_info("Output files:")
    print_info(f"  - JSON analysis: {json_filename}", indent=1)
    print_info(f"  - CSV transactions: {csv_filename}", indent=1)
    if valid_count > 0:
        print_info(f"  - Valid wallets list: {valid_wallets_filename}", indent=1)
        print_info(f"  - Frontrun config: {config_filename}", indent=1)
    print_success("Check the 'results' directory for all output files!")

if __name__ == "__main__":
    main()
