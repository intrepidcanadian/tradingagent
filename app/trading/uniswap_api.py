"""
Uniswap Trading API client.

Implements the 3-step swap flow:
1. check_approval — verify token allowance
2. quote — get executable quote with routing
3. swap — get signed transaction data

Reference: https://trade-api.gateway.uniswap.org/v1
"""

import httpx
import logging
from typing import Optional
from pydantic import BaseModel

from app.config import settings, CHAINS

logger = logging.getLogger(__name__)


class QuoteRequest(BaseModel):
    tokenIn: str
    tokenInChainId: int
    tokenOut: str
    tokenOutChainId: int
    amount: str
    type: str = "EXACT_INPUT"  # EXACT_INPUT or EXACT_OUTPUT
    slippageTolerance: float = 0.5


class SwapRequest(BaseModel):
    quoteId: str
    tokenIn: str
    tokenInChainId: int
    tokenOut: str
    tokenOutChainId: int
    amount: str
    type: str = "EXACT_INPUT"
    slippageTolerance: float = 0.5


class UniswapAPIClient:
    """Client for the Uniswap Trading API."""

    def __init__(self, api_key: str = "", base_url: str = ""):
        self.api_key = api_key or settings.uniswap_api_key
        self.base_url = base_url or settings.uniswap_api_base
        self.client = httpx.AsyncClient(timeout=30.0)

    @property
    def headers(self) -> dict:
        return {
            "x-api-key": self.api_key,
            "x-universal-router-version": "2.0",
            "Content-Type": "application/json",
        }

    async def check_approval(
        self,
        token: str,
        wallet_address: str,
        chain_id: int = 1,
        amount: str = "0",
    ) -> dict:
        """
        Step 1: Check if token approval is needed for Permit2.

        Returns approval data if needed, or confirmation if already approved.
        """
        payload = {
            "token": token,
            "walletAddress": wallet_address,
            "chainId": chain_id,
            "amount": amount,
        }

        logger.info(f"Checking approval for {token} on chain {chain_id}")

        response = await self.client.post(
            f"{self.base_url}/check_approval",
            json=payload,
            headers=self.headers,
        )
        response.raise_for_status()
        data = response.json()
        logger.info(f"Approval check result: {data.get('approval', {}).get('state', 'unknown')}")
        return data

    async def get_quote(self, request: QuoteRequest) -> dict:
        """
        Step 2: Get an executable quote with routing.

        Returns quote with routing info, gas estimate, and quote ID.
        The response format differs by routing type:
        - CLASSIC: quote.output.amount
        - UniswapX (DUTCH_V2, etc.): quote.orderInfo.outputs[0].startAmount
        """
        payload = {
            "tokenIn": request.tokenIn,
            "tokenInChainId": request.tokenInChainId,
            "tokenOut": request.tokenOut,
            "tokenOutChainId": request.tokenOutChainId,
            "amount": request.amount,
            "type": request.type,
            "slippageTolerance": request.slippageTolerance,
        }

        logger.info(
            f"Getting quote: {request.amount} of {request.tokenIn[:10]}... → {request.tokenOut[:10]}... "
            f"on chain {request.tokenInChainId}"
        )

        response = await self.client.post(
            f"{self.base_url}/quote",
            json=payload,
            headers=self.headers,
        )
        response.raise_for_status()
        data = response.json()

        routing = data.get("routing", "UNKNOWN")
        logger.info(f"Quote received — routing: {routing}")
        return data

    async def get_swap(
        self,
        quote_response: dict,
        permit_signature: Optional[str] = None,
        permit_data: Optional[dict] = None,
    ) -> dict:
        """
        Step 3: Get signed transaction data for execution.

        For CLASSIC routing: requires both signature + permitData
        For UniswapX routing: requires signature only (omit permitData)
        """
        routing = quote_response.get("routing", "CLASSIC")

        payload = {
            "quoteId": quote_response["quoteId"],
        }

        # Add permit data based on routing type
        if permit_signature:
            payload["permitSignature"] = permit_signature
        if routing == "CLASSIC" and permit_data:
            payload["permitData"] = permit_data

        logger.info(f"Getting swap transaction for quote {quote_response['quoteId']}")

        response = await self.client.post(
            f"{self.base_url}/swap",
            json=payload,
            headers=self.headers,
        )
        response.raise_for_status()
        data = response.json()
        logger.info(f"Swap transaction ready — gas: {data.get('gas', 'unknown')}")
        return data

    async def get_token_price(
        self,
        token_in: str,
        token_out: str,
        amount: str,
        chain_id: int = 1,
    ) -> dict:
        """
        Convenience: get a price quote (alias for get_quote with sensible defaults).
        """
        request = QuoteRequest(
            tokenIn=token_in,
            tokenInChainId=chain_id,
            tokenOut=token_out,
            tokenOutChainId=chain_id,
            amount=amount,
            type="EXACT_INPUT",
            slippageTolerance=settings.slippage_tolerance,
        )
        return await self.get_quote(request)

    async def close(self):
        await self.client.aclose()


# Singleton
uniswap_client = UniswapAPIClient()
