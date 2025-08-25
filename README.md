# Contested Wallet Checker V2

A tool for analyzing copy trading wallets and generating frontrunning bot configurations.

## Features

- Analyzes wallet trading patterns to identify copy traders
- Filters wallets based on multiple criteria for frontrunning suitability
- Generates configuration files for automated frontrunning bots
- Batch processing for multiple wallets
- Comprehensive filtering system to avoid false positives

## Configuration

The tool uses `config.json` for configuration. Here are the key parameters:

### Basic Configuration
- `rpc_url`: Solana RPC endpoint
- `blockLimit`: Number of blocks to search for copy traders after each buy
- `minAppearances`: Minimum times a trader must appear to be considered confirmed
- `excludeWallets`: List of wallet addresses to exclude from analysis
- `numBuysToCheck`: Number of recent unique token buys to analyze per wallet
- `walletBatchSize`: Number of wallets to process concurrently

### Frontrun Configuration (`frontrunConfig`)

#### Volume and Trading Filters
- `minAverageCopyTraderVolume`: Minimum average SOL bought by confirmed copytraders (default: 2.0)
- `minConfirmedCopyTradersRequired`: Minimum number of confirmed copytraders required (default: 2)
- `minPreferredBotCopyTradersRequired`: Minimum number of copytraders using preferred bots (default: 1)

#### Tip-based Filters
- `maxAcceptableTipToIncludeWallet`: Maximum tip amount allowed across all traders to include wallet (default: 0.15)
- `maxTipCapForBotConfig`: Cap for tip amounts when generating bot configuration (default: 0.1)
- `buyTipIncrement`: Amount to add to highest tip for frontrun configuration (default: 0.005)

#### **Low Tip Filters**
- `lowTipDefinitionThreshold`: Tip threshold below which traders are considered "low tip" (default: 0.01 SOL)
- `minLowTipTraderAverageVolume`: Minimum average SOL that must be bought by low-tip copytraders (default: 1.0 SOL)
- `minLowTipTraderCountRequired`: Minimum number of copytraders with tips under the threshold (default: 1)

The low tip filter helps identify wallets where copytraders who pay minimal tips are still buying substantial amounts, indicating genuine copy trading rather than automated bots with high tip requirements. It ensures both sufficient volume AND sufficient count of low-tip traders.

#### Trading Configuration
- `swapAmount`: Amount of SOL to use for frontrunning (default: 2.0)
- `sellTip`: Tip amount for sell transactions (default: 0.004)
- `dynamicJito`: Dynamic Jito configuration (default: 0)
- `buySlippageSelection`/`buySlippageValue`: Buy slippage settings
- `sellSlippageSelection`/`sellSlippageValue`: Sell slippage settings

## Usage

1. Create `wallets.txt` with one wallet address per line
2. Configure `config.json` with your RPC URL and desired parameters
3. Run the analyzer:
   ```bash
   python main.py
   ```

## Output Files

The tool generates several output files in the `results/` directory:

- `valid_wallets.txt`: List of wallets that passed all filters
- `frontrun_bot_config.txt`: Configuration file for frontrunning bots
- `bulk_copytrader_analysis.json`: Detailed analysis results in JSON format
- `bulk_copytrader_transactions.csv`: Transaction-level data in CSV format

## Filtering Logic

The tool applies multiple filters to ensure only high-quality master wallets are selected:

1. **Volume Filter**: Average copy volume must exceed `minAverageCopyTraderVolume`
2. **Trader Count Filter**: Must have at least `minConfirmedCopyTradersRequired` confirmed copytraders
3. **Bot Exclusion Filter**: Excludes wallets where all copytraders use excluded bots (Axiom, Photon, Hog)
4. **Tip Threshold Filter**: Excludes wallets with tips exceeding `maxAcceptableTipToIncludeWallet`
5. **Preferred Bot Filter**: Must have at least `minPreferredBotCopyTradersRequired` using preferred bots
6. **Same Tip/Bot Filter**: Excludes wallets where all copytraders use identical tips and bots
7. **Low Tip Filter**: Ensures there are at least `minLowTipTraderCountRequired` copytraders with tips below `lowTipDefinitionThreshold`, and they buy at least `minLowTipTraderAverageVolume` SOL on average

## Example Configuration

```json
{
    "rpc_url": "https://api.mainnet-beta.solana.com",
    "blockLimit": 5,
    "minAppearances": 2,
    "excludeWallets": [],
    "numBuysToCheck": 3,
    "walletBatchSize": 3,
    "frontrunConfig": {
        "minAverageCopyTraderVolume": 2.0,
        "minConfirmedCopyTradersRequired": 2,
        "minPreferredBotCopyTradersRequired": 1,
        "maxAcceptableTipToIncludeWallet": 0.15,
        "lowTipDefinitionThreshold": 0.01,
        "minLowTipTraderAverageVolume": 1.0,
        "minLowTipTraderCountRequired": 1
    }
}
```

This configuration will only accept wallets where:
- Copytraders buy at least 2.0 SOL on average (`minAverageCopyTraderVolume`)
- At least 2 confirmed copytraders exist (`minConfirmedCopyTradersRequired`)
- At least 1 copytrader uses a preferred bot (`minPreferredBotCopyTradersRequired`)
- No trader tips more than 0.15 SOL (`maxAcceptableTipToIncludeWallet`)
- At least 1 copytrader has tips under 0.01 SOL (`minLowTipTraderCountRequired`)
- Low-tip copytraders (< 0.01 SOL) buy at least 1.0 SOL on average (`minLowTipTraderAverageVolume`) 