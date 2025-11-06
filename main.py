from web3 import Web3
from eth_abi import encode
from typing import Dict, List, Tuple, Optional

import json

#ABIs

#MULTICALL3 ABI
MULTICALL3_ADDRESS = "0xcA11bde05977b3631167028862bE2a173976CA11"

MULTICALL3_ABI = [
  {
    "inputs": [
      {
        "components": [
          {
            "internalType": "address",
            "name": "target",
            "type": "address"
          },
          {
            "internalType": "bytes",
            "name": "callData",
            "type": "bytes"
          }
        ],
        "internalType": "struct Multicall3.Call[]",
        "name": "calls",
        "type": "tuple[]"
      }
    ],
    "name": "aggregate",
    "outputs": [
      {
        "internalType": "uint256",
        "name": "blockNumber",
        "type": "uint256"
      },
      {
        "internalType": "bytes[]",
        "name": "returnData",
        "type": "bytes[]"
      }
    ],
    "stateMutability": "payable",
    "type": "function"
  }
]

#UNISWAP V4
STATEVIEW_ADDRESS = "0xA3c0c9b65baD0b08107Aa264b0f3dB444b867A71"

STATEVIEW_ABI = [
  {
    "inputs": [
      {
        "internalType": "PoolId",
        "name": "poolId",
        "type": "bytes32"
      },
      {
        "internalType": "int24",
        "name": "tick",
        "type": "int24"
      }
    ],
    "name": "getTickInfo",
    "outputs": [
      {
        "internalType": "uint128",
        "name": "liquidityGross",
        "type": "uint128"
      },
      {
        "internalType": "int128",
        "name": "liquidityNet",
        "type": "int128"
      },
      {
        "internalType": "uint256",
        "name": "feeGrowthOutside0X128",
        "type": "uint256"
      },
      {
        "internalType": "uint256",
        "name": "feeGrowthOutside1X128",
        "type": "uint256"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "PoolId",
        "name": "poolId",
        "type": "bytes32"
      },
      {
        "internalType": "int16",
        "name": "tick",
        "type": "int16"
      }
    ],
    "name": "getTickBitmap",
    "outputs": [
      {
        "internalType": "uint256",
        "name": "tickBitmap",
        "type": "uint256"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "PoolId",
        "name": "poolId",
        "type": "bytes32"
      }
    ],
    "name": "getSlot0",
    "outputs": [
      {
        "internalType": "uint160",
        "name": "sqrtPriceX96",
        "type": "uint160"
      },
      {
        "internalType": "int24",
        "name": "tick",
        "type": "int24"
      },
      {
        "internalType": "uint24",
        "name": "protocolFee",
        "type": "uint24"
      },
      {
        "internalType": "uint24",
        "name": "lpFee",
        "type": "uint24"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "PoolId",
        "name": "poolId",
        "type": "bytes32"
      }
    ],
    "name": "getLiquidity",
    "outputs": [
      {
        "internalType": "uint128",
        "name": "liquidity",
        "type": "uint128"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  }
]
def compute_pool_id(
    token0: str,
    token1: str,
    fee: int,
    tickSpacing: int,
    hooks: str
) -> str:
    """
    Computes the pool ID for a given pair of tokens, fee, tick spacing, and hooks.
    """
    encoded = encode(
        ["address", "address", "uint24", "int24", "address"],
        [
            Web3.to_checksum_address(token0),
            Web3.to_checksum_address(token1),
            fee,
            tickSpacing,
            Web3.to_checksum_address(hooks)
        ]
    )
    pool_id = Web3.keccak(encoded)
    return pool_id.hex()

def tick_to_word_position(tick: int, tick_spacing: int) -> int:
    """
    Computes the word position of a given tick.
    """
    compressed = tick // tick_spacing
    if tick < 0 and tick % tick_spacing != 0:
        compressed -= 1
    return compressed >> 8

def get_word_range(tick_spacing: int) -> Tuple[int, int]:
    """Get min and max word positions for the full tick range"""
    min_tick = -887272
    max_tick = 887272
    min_word = tick_to_word_position(min_tick, tick_spacing)
    max_word = tick_to_word_position(max_tick, tick_spacing)
    return min_word, max_word

def test_multicall_limit(
    w3: Web3,
    multicall_contract,
    stateview_contract,
    pool_id_bytes: bytes,
    test_sizes: List[int] = None
) -> int:
    """
    Tests the maximum number of calls that can be made in a single multicall.
    """
    if test_sizes is None:
        test_sizes = [5000, 2000, 1000, 500, 250, 100]

    print("\n=== Testing Multicall Limits ===")

    # test multicall for bitmaps
    min_word, max_word = get_word_range(60)
    word_positions = list(range(min_word, min_word + max(test_sizes) + 1))

    for batch_size in test_sizes:
        print(f"Testing batch size: {batch_size}...", end=" ")

        try:
            # Create test calls
            calls = []
            for i in range(min(batch_size, len(word_positions))):
                call_data = stateview_contract.functions.getTickBitmap(
                    pool_id_bytes, word_positions[i]
                )._encode_transaction_data()

                calls.append((stateview_contract.address, call_data))

            # Try the multicall using aggregate
            block_number, return_data = multicall_contract.functions.aggregate(calls).call()

            print(f"✓ SUCCESS")
            return batch_size

        except Exception as e:
            print(f"✗ FAILED ({str(e)[:50]}...)")
            continue

    # If all fail, return a safe default
    print("Warning: All test sizes failed, using safe default of 50")
    return 50

def get_tick_bitmaps(
    w3: Web3,
    multicall_contract,
    stateview_contract,
    pool_id_bytes: bytes,
    tick_spacing: int,
    batch_size: int = 50
) -> Dict[int, int]:
    """
    Retrieves all tick bitmaps for a given pool using multicall.
    """
    print("\n=== Fetching Tick Bitmaps ===")

    min_word, max_word = get_word_range(tick_spacing)
    word_positions = list(range(min_word, max_word + 1))
    total_words = len(word_positions)

    print(f"Total word positions: {total_words}")
    print(f"Batch size: {batch_size}")
    print(f"Number of batches: {(total_words + batch_size - 1) // batch_size}")

    bitmaps = {}

    for i in range(0, total_words, batch_size):
        batch_words = word_positions[i:i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (total_words + batch_size - 1) // batch_size
        print(f"Processing batch {batch_num}/{total_batches}...", end=" ")

        try:
            calls = []
            for word_pos in batch_words:
                call_data = stateview_contract.functions.getTickBitmap(
                    pool_id_bytes, word_pos
                )._encode_transaction_data()
                calls.append((stateview_contract.address, call_data))

            _, return_data = multicall_contract.functions.aggregate(calls).call()

            # Decode
            for word_pos, data in zip(batch_words, return_data):
                bitmap = int.from_bytes(data, byteorder='big')
                if bitmap != 0:
                    bitmaps[word_pos] = bitmap

            print(f"✓ Found {len([b for b in return_data if int.from_bytes(b, byteorder='big') != 0])} non-zero bitmaps")

        except Exception as e:
            print(f"✗ Error: {e}")
            continue

    print(f"\nTotal non-zero bitmaps: {len(bitmaps)}")
    return bitmaps

def extract_tick_indices(bitmaps: Dict[int, int], tick_spacing: int) -> List[int]:
    """
    Extract initialized tick indices from bitmaps
    """
    print("\n=== Extracting Tick Indices ===")

    tick_indices = []

    for word_pos, bitmap in bitmaps.items():
        for i in range(256):
            # Check if tick is initialized at this position
            bit = 1
            initialized = (bitmap & (bit << i)) != 0

            if initialized:
                # Calculate tick index
                tick_index = (word_pos * 256 + i) * tick_spacing
                tick_indices.append(tick_index)

    tick_indices.sort()
    print(f"Found {len(tick_indices)} initialized ticks")

    if tick_indices:
        print(f"Tick range: {tick_indices[0]} to {tick_indices[-1]}")

    return tick_indices

def fetch_tick_info(
    w3: Web3,
    multicall_contract,
    stateview_contract,
    pool_id_bytes: bytes,
    tick_indices: List[int],
    batch_size: int = 50
) -> Dict[int, Dict[str, int]]:
    """
    Fetches tick information for all initialized ticks using multicall
    """
    print("\n=== Fetching Tick Liquidity Information ===")

    total_ticks = len(tick_indices)
    print(f"Total ticks: {total_ticks}")
    print(f"Batch size: {batch_size}")

    tick_info = {}

    for i in range(0, total_ticks, batch_size):
        batch_ticks = tick_indices[i:i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (total_ticks + batch_size - 1) // batch_size

        print(f"Processing batch {batch_num}/{total_batches}...", end=" ")

        try:
            calls = []
            for tick in batch_ticks:
                call_data = stateview_contract.functions.getTickInfo(
                    pool_id_bytes, tick
                )._encode_transaction_data()
                calls.append((stateview_contract.address, call_data))

            _, return_data = multicall_contract.functions.aggregate(calls).call()

            # Decode
            for tick, data in zip(batch_ticks, return_data):
                decoded = w3.codec.decode(
                    ['uint128', 'int128', 'uint256', 'uint256'],
                    data
                )
                tick_info[tick] = {
                    'liquidityGross': decoded[0],
                    'liquidityNet': decoded[1],
                    'feeGrowthOutside0X128': decoded[2],
                    'feeGrowthOutside1X128': decoded[3]
                }

            print(f"✓ Processed {len(batch_ticks)} ticks")

        except Exception as e:
            print(f"✗ Error: {e}")
            continue

    return tick_info

def get_pool_state(
    w3: Web3,
    state_view_contract,
    pool_id_bytes: bytes
) -> Dict:
    """
    Get current pool state (slot0 and liquidity)
    """
    print("\n=== Fetching Pool State ===")

    try:
        # Get slot0
        slot0 = state_view_contract.functions.getSlot0(pool_id_bytes).call()

        # Get liquidity
        liquidity = state_view_contract.functions.getLiquidity(pool_id_bytes).call()

        state = {
            'sqrtPriceX96': slot0[0],
            'tick': slot0[1],
            'protocolFee': slot0[2],
            'lpFee': slot0[3],
            'liquidity': liquidity
        }

        print(f"Current tick: {state['tick']}")
        print(f"Current liquidity: {state['liquidity']}")
        print(f"sqrtPriceX96: {state['sqrtPriceX96']}")

        return state

    except Exception as e:
        print(f"Error fetching pool state: {e}")
        return None

def fetch_all_tick_liquidity(
    rpc_url: str,
    pool_id: str,
    tick_spacing: int,
    stateview_address: str = STATEVIEW_ADDRESS,
    multicall_address: str = MULTICALL3_ADDRESS,
    auto_detect_batch_size: bool = True,
    manual_batch_size: Optional[int] = None
) -> Dict:
    """
    Main function to fetch all tick liquidity info

    args:
        rpc_url: RPC endpoint URL
        pool_id: Pool ID as hex string
        tick_spacing: Tick spacing of the pool
        stateview_address: Address of the state view contract
        multicall_address: Address of the multicall contract
        auto_detect_batch_size: Whether to automatically detect the batch size
        manual_batch_size: Manual batch size to use if auto detection is disabled

    returns:
        Dictionary containing all tick liquidity information and pool state
    """

    print("="*60)
    print("Uniswap V4 Liquididty Fetcher")
    print("="*60)

    # Initialize Web3
    w3 = Web3(Web3.HTTPProvider(rpc_url))
    if not w3.is_connected():
        raise ConnectionError("Failed to connect to RPC endpoint")

    print(f"Connected to RPC endpoint")
    print(f"pool ID: {pool_id}")
    print(f"Tick spacing: {tick_spacing}")

    # contracts setup

    multicall_contract = w3.eth.contract(address=Web3.to_checksum_address(multicall_address), abi=MULTICALL3_ABI)
    stateview_contract = w3.eth.contract(address=Web3.to_checksum_address(stateview_address), abi=STATEVIEW_ABI)

    # Ensure pool_id_bytes is exactly 32 bytes
    if pool_id.startswith('0x'):
        pool_id_bytes = bytes.fromhex(pool_id[2:])
    else:
        pool_id_bytes = bytes.fromhex(pool_id)

    # Pad to 32 bytes if needed
    if len(pool_id_bytes) < 32:
        pool_id_bytes = pool_id_bytes.rjust(32, b'\x00')
    elif len(pool_id_bytes) > 32:
        pool_id_bytes = pool_id_bytes[:32]

    # Get batch size
    if auto_detect_batch_size:
        batch_size = test_multicall_limit(w3, multicall_contract, stateview_contract, pool_id_bytes)
    else:
        batch_size = manual_batch_size or 50
        print(f"Using manual batch size: {batch_size}")

    # get pool state
    pool_state = get_pool_state(w3, stateview_contract, pool_id_bytes)

    # get tick bitmaps
    bitmaps = get_tick_bitmaps(w3, multicall_contract, stateview_contract, pool_id_bytes, tick_spacing, batch_size)

    # extract tick indices
    tick_indices = extract_tick_indices(bitmaps, tick_spacing)

    # fetch tick info
    tick_info = fetch_tick_info(w3, multicall_contract, stateview_contract, pool_id_bytes, tick_indices, batch_size)

    # compile results
    result = {
        'pool_id': pool_id,
        'batch_size': batch_size,
        'tick_spacing': tick_spacing,
        'pool_state': pool_state,
        'tick_info': tick_info,
        'total_ticks': len(tick_indices)
    }
    print("\n" + "="*60)
    print("✓ Fetch Complete")
    print("="*60)
    print(f"Total initialized ticks: {len(tick_info)}")
    print(f"Batch size used: {batch_size}")

    return result

def analyze_tick_liquidity(result: Dict) -> Dict:
    """
    Analyze tick liquidity data to find liquidity hotspots
    """
    print("\n" + "="*60)
    print("Liquidity Analysis")
    print("="*60)

    tick_info = result['tick_info']
    current_tick = result['pool_state']['tick']

    if not tick_info:
        return None

    total_gross = sum(data['liquidityGross'] for data in tick_info.values())
    ticks_above = sum(1 for tick in tick_info.keys() if tick > current_tick)
    ticks_below = sum(1 for tick in tick_info.keys() if tick <= current_tick)

    analysis = {
        'total_ticks_with_liquidity': len(tick_info),
        'total_liquidity_gross': total_gross,
        'ticks_above_current': ticks_above,
        'ticks_below_current': ticks_below,
        'current_tick': current_tick,
        'min_tick': min(tick_info.keys()),
        'max_tick': max(tick_info.keys()),
        'tick_range': max(tick_info.keys()) - min(tick_info.keys())
    }

    return analysis

# Example usage
if __name__ == "__main__":
    RPC_URL = "https://base-mainnet.g.alchemy.com/v2/SYuDeVo6P2pRoIZaTC3_h"
    POOL_CONFIG = {
        "token0": "0x1111111111166b7FE7bd91427724B487980aFc69",  # ETH
        "token1": "0xcaf75598B8b9a6E645B60D882845d361F549f5EC",  # USDC
        "fee": 30000,  # 0.3%
        "tickSpacing": 200,
        "hooks": "0xd61a675f8a0c67a73dc3b54fb7318b4d91409040"
    }

    # Compute pool ID
    pool_id = compute_pool_id(
        POOL_CONFIG["token0"],
        POOL_CONFIG["token1"],
        POOL_CONFIG["fee"],
        POOL_CONFIG["tickSpacing"],
        POOL_CONFIG["hooks"]
    )

    print(f"Computed Pool ID: {pool_id}")

    # Fetch tick liquidity
    result = fetch_all_tick_liquidity(
        rpc_url=RPC_URL,
        pool_id=pool_id,
        tick_spacing=POOL_CONFIG["tickSpacing"],
        auto_detect_batch_size=True
    )

    # Analyze results
    analysis = analyze_tick_liquidity(result)

    if analysis:
        print("\n=== Liquidity Analysis ===")
        for key, value in analysis.items():
            print(f"{key}: {value}")

        # Print top ticks by liquidity
        print("\n=== Top 10 Ticks by Liquidity ===")
        sorted_ticks = sorted(
            result['tick_info'].items(),
            key=lambda x: x[1]['liquidityGross'],
            reverse=True
        )[:10]

        for tick, data in sorted_ticks:
            print(f"Tick {tick}: Gross={data['liquidityGross']}, Net={data['liquidityNet']}")

        # Save tick data to CSV
        import csv
        csv_filename = f'{pool_id}_liq.csv'
        with open(csv_filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['tick_lower', 'tick_upper', 'liq_gross', 'liq_net', 'feegrowth0', 'feegrowth1'])

            for tick, data in sorted(result['tick_info'].items()):
                tick_upper = tick + POOL_CONFIG['tickSpacing']
                writer.writerow([
                    tick,
                    tick_upper,
                    data['liquidityGross'],
                    data['liquidityNet'],
                    data['feeGrowthOutside0X128'],
                    data['feeGrowthOutside1X128']
                ])

        print(f"\n✓ Tick data saved to {csv_filename}")

        # Save pool state to JSON
        json_filename = f'{pool_id}.json'
        pool_output = {
            'pool_config': {
                'token0': POOL_CONFIG['token0'],
                'token1': POOL_CONFIG['token1'],
                'fee': POOL_CONFIG['fee'],
                'tickSpacing': POOL_CONFIG['tickSpacing'],
                'hooks': POOL_CONFIG['hooks']
            },
            'pool_id': pool_id,
            'sqrt96': result['pool_state']['sqrtPriceX96'],
            'tick': result['pool_state']['tick'],
            'protocol_fee': result['pool_state']['protocolFee'],
            'lp_fee': result['pool_state']['lpFee'],
            'liquidity': result['pool_state']['liquidity']
        }

        with open(json_filename, 'w') as f:
            json.dump(pool_output, f, indent=2)

        print(f"✓ Pool state saved to {json_filename}")

        # Also save combined data
        output = {
            'pool_id': pool_id,
            'pool_config': POOL_CONFIG,
            'pool_state': result['pool_state'],
            'tick_info': {str(k): v for k, v in result['tick_info'].items()},
            'analysis': analysis,
            'batch_size_used': result['batch_size']
        }

        with open('tick_liquidity_data.json', 'w') as f:
            json.dump(output, f, indent=2)

        print("✓ Combined results saved to tick_liquidity_data.json")