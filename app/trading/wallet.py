"""
Wallet management — key handling, chain connection, transaction signing.
"""

import logging
from typing import Optional
from eth_account import Account
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from app.config import settings, CHAINS, PERMIT2_ADDRESS

logger = logging.getLogger(__name__)


# ERC20 minimal ABI for approve/allowance/balanceOf
ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [
            {"name": "_owner", "type": "address"},
            {"name": "_spender", "type": "address"},
        ],
        "name": "allowance",
        "outputs": [{"name": "", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": False,
        "inputs": [
            {"name": "_spender", "type": "address"},
            {"name": "_value", "type": "uint256"},
        ],
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
]


class Wallet:
    """Manages wallet connection and transaction signing."""

    def __init__(
        self,
        private_key: str = "",
        rpc_url: str = "",
        chain_id: int = 1,
    ):
        self.private_key = private_key or settings.private_key
        self.rpc_url = rpc_url or settings.rpc_url
        self.chain_id = chain_id or settings.chain_id

        # Set up Web3
        self.w3 = Web3(Web3.HTTPProvider(self.rpc_url))

        # Add POA middleware for chains that need it (Polygon, BSC, etc.)
        if self.chain_id in (137, 56, 42161, 8453, 10):
            self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

        # Set up account
        if self.private_key and not self.private_key.startswith("your_"):
            self.account = Account.from_key(self.private_key)
            self.address = self.account.address
        else:
            self.account = None
            self.address = None

        chain_info = CHAINS.get(self.chain_id, {})
        logger.info(
            f"Wallet initialized — chain: {chain_info.get('name', self.chain_id)}, "
            f"address: {self.address or 'not configured'}"
        )

    @property
    def chain_info(self) -> dict:
        return CHAINS.get(self.chain_id, {"name": f"Chain {self.chain_id}"})

    def get_balance(self, token_address: Optional[str] = None) -> dict:
        """Get native or ERC20 token balance."""
        if not self.address:
            return {"error": "Wallet not configured"}

        if token_address is None:
            # Native balance
            balance_wei = self.w3.eth.get_balance(self.address)
            return {
                "address": self.address,
                "balance_wei": str(balance_wei),
                "balance": str(Web3.from_wei(balance_wei, "ether")),
                "symbol": self.chain_info.get("native", "ETH"),
                "chain_id": self.chain_id,
            }
        else:
            # ERC20 balance
            token = self.w3.eth.contract(
                address=Web3.to_checksum_address(token_address),
                abi=ERC20_ABI,
            )
            balance = token.functions.balanceOf(self.address).call()
            decimals = token.functions.decimals().call()
            symbol = token.functions.symbol().call()

            return {
                "address": self.address,
                "token": token_address,
                "balance_raw": str(balance),
                "balance": str(balance / (10**decimals)),
                "decimals": decimals,
                "symbol": symbol,
                "chain_id": self.chain_id,
            }

    def check_allowance(self, token_address: str, spender: str = PERMIT2_ADDRESS) -> dict:
        """Check token allowance for a spender (defaults to Permit2)."""
        if not self.address:
            return {"error": "Wallet not configured"}

        token = self.w3.eth.contract(
            address=Web3.to_checksum_address(token_address),
            abi=ERC20_ABI,
        )
        allowance = token.functions.allowance(
            self.address, Web3.to_checksum_address(spender)
        ).call()
        decimals = token.functions.decimals().call()

        return {
            "token": token_address,
            "spender": spender,
            "allowance_raw": str(allowance),
            "allowance": str(allowance / (10**decimals)),
            "decimals": decimals,
        }

    def approve_token(self, token_address: str, spender: str = PERMIT2_ADDRESS, amount: int = 2**256 - 1) -> dict:
        """Approve a spender to use tokens (defaults to max approval for Permit2)."""
        if not self.account:
            return {"error": "Wallet not configured (no private key)"}

        if settings.dry_run:
            return {"status": "dry_run", "message": "Would approve token", "token": token_address, "spender": spender}

        token = self.w3.eth.contract(
            address=Web3.to_checksum_address(token_address),
            abi=ERC20_ABI,
        )

        tx = token.functions.approve(
            Web3.to_checksum_address(spender), amount
        ).build_transaction({
            "from": self.address,
            "nonce": self.w3.eth.get_transaction_count(self.address),
            "gas": 60000,
            "gasPrice": self.w3.eth.gas_price,
            "chainId": self.chain_id,
        })

        signed = self.account.sign_transaction(tx)
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        return {
            "status": "approved" if receipt["status"] == 1 else "failed",
            "tx_hash": tx_hash.hex(),
            "gas_used": receipt["gasUsed"],
        }

    def sign_and_send(self, tx_data: dict) -> dict:
        """Sign and send a pre-built transaction (e.g., from Uniswap swap response)."""
        if not self.account:
            return {"error": "Wallet not configured (no private key)"}

        if settings.dry_run:
            return {
                "status": "dry_run",
                "message": "Would sign and send transaction",
                "to": tx_data.get("to", "unknown"),
                "value": tx_data.get("value", "0"),
            }

        tx = {
            "to": Web3.to_checksum_address(tx_data["to"]),
            "data": tx_data["data"],
            "value": int(tx_data.get("value", 0), 16) if isinstance(tx_data.get("value"), str) else int(tx_data.get("value", 0)),
            "gas": int(tx_data.get("gas", 300000)),
            "nonce": self.w3.eth.get_transaction_count(self.address),
            "chainId": self.chain_id,
        }

        # Use gas price from tx_data if provided, otherwise estimate
        if "gasPrice" in tx_data:
            tx["gasPrice"] = int(tx_data["gasPrice"])
        else:
            tx["gasPrice"] = self.w3.eth.gas_price

        signed = self.account.sign_transaction(tx)
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        return {
            "status": "success" if receipt["status"] == 1 else "failed",
            "tx_hash": tx_hash.hex(),
            "gas_used": receipt["gasUsed"],
            "block_number": receipt["blockNumber"],
        }


# Singleton
wallet = Wallet()
