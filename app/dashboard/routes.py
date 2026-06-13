"""
Dashboard API routes — REST endpoints for the web dashboard.
"""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.agent.trading_agent import agent
from app.trading.wallet import wallet
from app.trading.uniswap_api import uniswap_client, QuoteRequest
from app.trading.models import TradeRequest, TradeAction
from app.agent.strategies import list_strategies, get_strategy
from app.config import settings, CHAINS, KNOWN_TOKENS

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["dashboard"])


# ── Request/Response models ──────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str


class AnalyzeRequest(BaseModel):
    prompt: str


class SwapRequest(BaseModel):
    token_in: str
    token_out: str
    amount: str
    chain_id: int = 1
    slippage: float = 0.5


class PriceRequest(BaseModel):
    token_in: str
    token_out: str
    amount: str = "1"
    chain_id: int = 1


class BalanceRequest(BaseModel):
    token_address: Optional[str] = None


class ApproveRequest(BaseModel):
    token_address: str
    spender: Optional[str] = None


# ── Agent endpoints ──────────────────────────────────────────────────────

@router.post("/chat")
async def chat(req: ChatRequest):
    """Chat with the AI trading agent."""
    response = await agent.chat(req.message)
    return {"response": response}


@router.post("/analyze")
async def analyze(req: AnalyzeRequest):
    """Ask the agent to analyze a trading situation."""
    decision = await agent.analyze_and_decide(req.prompt)
    return decision.model_dump(mode="json")


# ── Trading endpoints ─────────────────────────────────────────────────────

@router.post("/quote")
async def get_quote(req: PriceRequest):
    """Get a price quote for a token pair."""
    try:
        result = await agent.get_price(req.token_in, req.token_out, req.amount, req.chain_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/swap")
async def execute_swap(req: SwapRequest):
    """Execute a swap (or dry run if DRY_RUN=true)."""
    try:
        trade = TradeRequest(
            token_in=req.token_in,
            token_out=req.token_out,
            amount=req.amount,
            chain_id=req.chain_id,
            slippage=req.slippage,
            action=TradeAction.SWAP,
        )
        result = await agent.execute_trade(trade)
        return result.model_dump(mode="json")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Wallet endpoints ─────────────────────────────────────────────────────

@router.get("/wallet/balance")
async def get_balance(token: Optional[str] = Query(None)):
    """Get wallet balance (native or ERC20)."""
    return wallet.get_balance(token)


@router.get("/wallet/allowance")
async def get_allowance(token: str, spender: Optional[str] = Query(None)):
    """Check token allowance."""
    try:
        return wallet.check_allowance(token, spender or "0x000000000022D473030F116dDEE9F6B43aC78BA3")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/wallet/approve")
async def approve_token(req: ApproveRequest):
    """Approve a token for spending."""
    try:
        return wallet.approve_token(req.token_address, req.spender or "0x000000000022D473030F116dDEE9F6B43aC78BA3")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Info endpoints ────────────────────────────────────────────────────────

@router.get("/history")
async def get_history():
    """Get trade history and agent decisions."""
    return agent.get_history()


@router.get("/strategies")
async def get_strategies():
    """List available trading strategies."""
    return list_strategies()


@router.get("/strategy/{name}")
async def get_strategy_detail(name: str):
    """Get details of a specific strategy."""
    try:
        return get_strategy(name)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/chains")
async def get_chains():
    """List supported chains."""
    return {str(k): v for k, v in CHAINS.items()}


@router.get("/tokens")
async def get_tokens(chain_id: int = Query(1)):
    """List known tokens for a chain."""
    tokens = KNOWN_TOKENS.get(chain_id, {})
    return {"chain_id": chain_id, "tokens": tokens}


@router.get("/config")
async def get_config():
    """Get current configuration (safe subset — no secrets)."""
    return {
        "chain_id": settings.chain_id,
        "chain_name": CHAINS.get(settings.chain_id, {}).get("name", "Unknown"),
        "wallet_address": wallet.address,
        "max_trade_size_usd": settings.max_trade_size_usd,
        "slippage_tolerance": settings.slippage_tolerance,
        "dry_run": settings.dry_run,
        "model": settings.model,
    }


@router.get("/status")
async def get_status():
    """Get overall system status."""
    return {
        "status": "running",
        "dry_run": settings.dry_run,
        "wallet_connected": wallet.address is not None,
        "wallet_address": wallet.address,
        "chain": CHAINS.get(settings.chain_id, {}).get("name", "Unknown"),
        "total_trades": len(agent.trade_history),
        "total_decisions": len(agent.decisions),
    }
