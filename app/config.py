"""
Configuration module — loads settings from environment variables.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    # Uniswap Trading API
    uniswap_api_key: str = Field(default="", description="Uniswap Trading API key")
    uniswap_api_base: str = "https://trade-api.gateway.uniswap.org/v1"

    # Wallet
    private_key: str = Field(default="", description="Wallet private key (hex)")
    chain_id: int = Field(default=1, description="EVM chain ID")
    rpc_url: str = Field(
        default="https://eth-mainnet.g.alchemy.com/v2/demo",
        description="JSON-RPC endpoint URL",
    )

    # AI
    openai_api_key: str = Field(default="", description="OpenAI API key")
    model: str = Field(default="gpt-4o", description="LLM model to use")

    # Trading
    max_trade_size_usd: float = Field(default=100.0, description="Max trade size in USD")
    slippage_tolerance: float = Field(default=0.5, description="Slippage tolerance %")
    dry_run: bool = Field(default=True, description="If True, no real transactions")

    # Server
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


# Supported chains
CHAINS = {
    1: {"name": "Ethereum", "router": "0x66a9893cc07d91d95644aedd05d03f95e1dba8af", "native": "ETH"},
    10: {"name": "Optimism", "router": "0x851116d9223fabed8e56c0e6b8ad0c31d98b3507", "native": "ETH"},
    137: {"name": "Polygon", "router": "0x1095692a6237d83c6a72f3f5efedb9a67043f70b", "native": "MATIC"},
    42161: {"name": "Arbitrum", "router": "0xe6c07c56b6939e581893339a98b03a542e209a02", "native": "ETH"},
    8453: {"name": "Base", "router": "0x6ff5693b99c7b15502de85c0f1e1e11c04e8b8a9", "native": "ETH"},
}

# Permit2 universal address (same on all chains)
PERMIT2_ADDRESS = "0x000000000022D473030F116dDEE9F6B43aC78BA3"

# Well-known token addresses per chain
KNOWN_TOKENS = {
    1: {
        "WETH": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
        "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
        "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
        "DAI": "0x6B175474E89094C44Da98b954EedeAC495271d0F",
        "WBTC": "0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599",
    },
    8453: {
        "WETH": "0x4200000000000000000000000000000000000006",
        "USDC": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
        "USDT": "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2",
        "DAI": "0x50c5725949A6F0c72E6C4a641F24049A917DB0Cb",
    },
}

settings = Settings()
