"""
AI Trading Agent — LLM-powered decision engine for Uniswap trades.

The agent analyzes market conditions and decides whether to buy, sell, swap, or hold.
It uses the Uniswap Trading API for price discovery and execution.
"""

import json
import logging
import uuid
from datetime import datetime
from typing import Optional, List

from openai import AsyncOpenAI

from app.config import settings, KNOWN_TOKENS
from app.trading.models import (
    TradeAction, TradeRequest, TradeResult, TradeStatus,
    AgentDecision, MarketData,
)
from app.trading.uniswap_api import UniswapAPIClient, QuoteRequest, uniswap_client
from app.trading.wallet import Wallet, wallet

logger = logging.getLogger(__name__)

# ── System prompt for the trading agent ──────────────────────────────────
SYSTEM_PROMPT = """You are an expert DeFi trading agent specializing in Uniswap swaps.

Your job:
1. Analyze market conditions and token fundamentals
2. Identify profitable swap opportunities
3. Manage risk with position sizing and slippage controls
4. Execute trades via the Uniswap Trading API

You have access to these tools:
- get_price(token_in, token_out, amount, chain_id): Get current Uniswap price quote
- get_balance(token_address): Get wallet balance for a token
- execute_swap(token_in, token_out, amount, chain_id): Execute a swap (requires user confirmation)
- get_market_data(token): Get market data (price, volume, liquidity)

Trading rules:
- Never exceed max_trade_size_usd ($MAX_TRADE_SIZE)
- Always use slippage tolerance of SLIPPAGE%
- Prefer high-liquidity pairs (USDC, WETH, USDT as intermediaries)
- Consider gas costs — avoid trades where gas > 5% of trade value
- If uncertain, recommend HOLD and explain why

Supported chains: Ethereum (1), Base (8453), Arbitrum (42161), Optimism (10), Polygon (137)

When responding, always use this JSON format:
{
    "action": "swap|buy|sell|hold",
    "token_in": "0x... or SYMBOL",
    "token_out": "0x... or SYMBOL",
    "amount": "human-readable amount",
    "confidence": 0.0-1.0,
    "reasoning": "detailed explanation of why this trade makes sense",
    "market_analysis": "current market conditions",
    "risk_assessment": "risk level and factors"
}
"""


class TradingAgent:
    """AI-powered trading agent for Uniswap."""

    def __init__(self):
        self._client: Optional[AsyncOpenAI] = None
        self.model = settings.model
        self.uniswap = uniswap_client
        self.wallet = wallet
        self.trade_history: List[TradeResult] = []
        self.decisions: List[AgentDecision] = []
        self.is_running = False

        # Build dynamic system prompt with current settings
        self.system_prompt = SYSTEM_PROMPT.replace(
            "$MAX_TRADE_SIZE", str(settings.max_trade_size_usd)
        ).replace("SLIPPAGE", str(settings.slippage_tolerance))

    @property
    def client(self) -> AsyncOpenAI:
        if self._client is None:
            if not settings.openai_api_key:
                raise RuntimeError("OPENAI_API_KEY not set. Set it in .env or environment.")
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        return self._client

    def resolve_token(self, symbol_or_address: str, chain_id: int = 1) -> str:
        """Resolve a token symbol to its address, or pass through if already an address."""
        if symbol_or_address.startswith("0x"):
            return symbol_or_address

        tokens = KNOWN_TOKENS.get(chain_id, {})
        address = tokens.get(symbol_or_address.upper())
        if address:
            return address

        raise ValueError(f"Unknown token symbol '{symbol_or_address}' on chain {chain_id}")

    async def analyze_and_decide(self, user_prompt: str) -> AgentDecision:
        """
        Ask the AI agent to analyze a situation and make a trading decision.
        """
        logger.info(f"Agent analyzing: {user_prompt}")

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            data = json.loads(content)

            decision = AgentDecision(
                action=TradeAction(data.get("action", "hold")),
                token_in=data.get("token_in", ""),
                token_out=data.get("token_out", ""),
                amount=data.get("amount", ""),
                confidence=data.get("confidence", 0.0),
                reasoning=data.get("reasoning", ""),
                market_analysis=data.get("market_analysis", ""),
                risk_assessment=data.get("risk_assessment", ""),
            )

            self.decisions.append(decision)
            logger.info(f"Agent decision: {decision.action} (confidence: {decision.confidence})")
            return decision

        except Exception as e:
            logger.error(f"Agent analysis failed: {e}")
            return AgentDecision(
                action=TradeAction.HOLD,
                reasoning=f"Analysis failed: {str(e)}",
                confidence=0.0,
            )

    async def get_price(self, token_in: str, token_out: str, amount: str = "1", chain_id: int = 1) -> dict:
        """Get current price quote for a token pair."""
        try:
            token_in_addr = self.resolve_token(token_in, chain_id)
            token_out_addr = self.resolve_token(token_out, chain_id)

            quote = await self.uniswap.get_token_price(
                token_in=token_in_addr,
                token_out=token_out_addr,
                amount=amount,
                chain_id=chain_id,
            )
            return {"status": "ok", "quote": quote}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    async def execute_trade(self, request: TradeRequest) -> TradeResult:
        """
        Execute a full swap: quote → approve → swap → send tx.
        Respects dry_run mode.
        """
        trade_id = str(uuid.uuid4())[:8]
        result = TradeResult(
            id=trade_id,
            status=TradeStatus.PENDING,
            action=request.action,
            token_in=request.token_in,
            token_out=request.token_out,
            amount_in=request.amount,
        )

        try:
            # Resolve tokens
            token_in_addr = self.resolve_token(request.token_in, request.chain_id)
            token_out_addr = self.resolve_token(request.token_out, request.chain_id)

            # Step 1: Get quote
            result.status = TradeStatus.QUOTED
            quote_req = QuoteRequest(
                tokenIn=token_in_addr,
                tokenInChainId=request.chain_id,
                tokenOut=token_out_addr,
                tokenOutChainId=request.chain_id,
                amount=request.amount,
                type="EXACT_INPUT",
                slippageTolerance=request.slippage,
            )
            quote = await self.uniswap.get_quote(quote_req)
            result.routing = quote.get("routing", "UNKNOWN")

            # Extract output amount based on routing type
            if quote.get("routing") in ("CLASSIC", None):
                amount_out = quote.get("quote", {}).get("output", {}).get("amount", "0")
            else:
                outputs = quote.get("quote", {}).get("orderInfo", {}).get("outputs", [])
                amount_out = outputs[0]["startAmount"] if outputs else "0"

            result.amount_out = amount_out
            result.gas_estimate = str(quote.get("gas", "unknown"))

            # Step 2: Check approval
            result.status = TradeStatus.APPROVED
            approval = await self.uniswap.check_approval(
                token=token_in_addr,
                wallet_address=self.wallet.address or "0x0",
                chain_id=request.chain_id,
                amount=request.amount,
            )

            # Step 3: Get swap transaction
            result.status = TradeStatus.EXECUTING
            swap_data = await self.uniswap.get_swap(quote)

            # Step 4: Execute (or dry run)
            if settings.dry_run:
                result.status = TradeStatus.DRY_RUN
                result.agent_reasoning = "DRY RUN mode — no transaction sent"
                logger.info(f"[DRY RUN] Trade {trade_id} would execute: {token_in_addr} → {token_out_addr}")
            else:
                tx_result = self.wallet.sign_and_send(swap_data.get("swap", {}))
                if tx_result.get("status") == "success":
                    result.status = TradeStatus.COMPLETED
                    result.tx_hash = tx_result.get("tx_hash", "")
                else:
                    result.status = TradeStatus.FAILED
                    result.error = tx_result.get("error", "Transaction failed")

            self.trade_history.append(result)
            logger.info(f"Trade {trade_id}: {result.status} — {result.token_in} → {result.token_out}")
            return result

        except Exception as e:
            result.status = TradeStatus.FAILED
            result.error = str(e)
            self.trade_history.append(result)
            logger.error(f"Trade {trade_id} failed: {e}")
            return result

    async def chat(self, user_message: str) -> str:
        """
        Conversational interface — user sends a message, agent responds with analysis/actions.
        """
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.4,
            )
            return response.choices[0].message.content or "No response generated."
        except Exception as e:
            return f"Error: {str(e)}"

    def get_history(self) -> dict:
        """Get trade history summary."""
        return {
            "total_trades": len(self.trade_history),
            "completed": sum(1 for t in self.trade_history if t.status == TradeStatus.COMPLETED),
            "failed": sum(1 for t in self.trade_history if t.status == TradeStatus.FAILED),
            "dry_runs": sum(1 for t in self.trade_history if t.status == TradeStatus.DRY_RUN),
            "trades": [t.model_dump(mode="json") for t in self.trade_history[-20:]],
            "decisions": [d.model_dump(mode="json") for d in self.decisions[-10:]],
        }


# Singleton
agent = TradingAgent()
