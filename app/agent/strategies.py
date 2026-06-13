"""
Pre-built trading strategies for common DeFi patterns.
"""

from typing import List, Dict
from app.trading.models import TradeAction


STRATEGIES: Dict[str, dict] = {
    "dca": {
        "name": "Dollar-Cost Averaging",
        "description": "Buy a fixed amount of a token at regular intervals regardless of price.",
        "parameters": {
            "token": "Target token to accumulate",
            "amount_per_buy": "USD amount per purchase",
            "interval_minutes": "Minutes between buys",
            "max_buys": "Maximum number of buys (0 = unlimited)",
        },
    },
    "arbitrage": {
        "name": "Cross-DEX Arbitrage",
        "description": "Monitor price differences between Uniswap pools and alert on profitable spreads.",
        "parameters": {
            "token_pair": "Token pair to monitor",
            "min_spread_pct": "Minimum spread % to trigger alert",
            "max_trade_size": "Maximum trade size per arbitrage",
        },
    },
    "momentum": {
        "name": "Momentum Trading",
        "description": "Buy tokens showing upward price momentum, sell when momentum reverses.",
        "parameters": {
            "lookback_periods": "Number of periods to analyze",
            "entry_threshold": "Momentum score to trigger buy",
            "exit_threshold": "Momentum score to trigger sell",
            "stop_loss_pct": "Stop loss percentage",
        },
    },
    "mean_reversion": {
        "name": "Mean Reversion",
        "description": "Buy oversold tokens and sell overbought tokens based on deviation from moving average.",
        "parameters": {
            "ma_period": "Moving average period",
            "buy_deviation": "Buy when price is X% below MA",
            "sell_deviation": "Sell when price is X% above MA",
        },
    },
    "gas_optimizer": {
        "name": "Gas-Optimized Trading",
        "description": "Time trades to low-gas periods and use L2 chains when gas on L1 is high.",
        "parameters": {
            "max_gas_gwei": "Maximum gas price to trade at",
            "preferred_chains": "Ordered list of chains by preference",
            "bridge_if_cheaper": "Bridge to L2 if gas savings > bridge cost",
        },
    },
}


def get_strategy(name: str) -> dict:
    """Get a strategy by name."""
    strategy = STRATEGIES.get(name)
    if not strategy:
        raise ValueError(f"Unknown strategy: {name}. Available: {list(STRATEGIES.keys())}")
    return strategy


def list_strategies() -> List[dict]:
    """List all available strategies."""
    return [{"key": k, **v} for k, v in STRATEGIES.items()]
