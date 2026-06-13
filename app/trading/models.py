"""
Data models for trading operations.
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from enum import Enum


class TradeStatus(str, Enum):
    PENDING = "pending"
    QUOTED = "quoted"
    APPROVED = "approved"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    DRY_RUN = "dry_run"


class TradeAction(str, Enum):
    SWAP = "swap"
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


class TradeRequest(BaseModel):
    """User-initiated trade request."""
    token_in: str  # address or symbol
    token_out: str  # address or symbol
    amount: str  # human-readable amount
    chain_id: int = 1
    slippage: float = 0.5
    action: TradeAction = TradeAction.SWAP


class TradeResult(BaseModel):
    """Result of a trade operation."""
    id: str
    status: TradeStatus
    action: TradeAction
    token_in: str
    token_out: str
    amount_in: str
    amount_out: str = ""
    price_impact: str = ""
    gas_estimate: str = ""
    tx_hash: str = ""
    routing: str = ""
    error: str = ""
    timestamp: datetime = datetime.now()
    agent_reasoning: str = ""


class AgentDecision(BaseModel):
    """AI agent's trading decision."""
    action: TradeAction
    token_in: str = ""
    token_out: str = ""
    amount: str = ""
    confidence: float = 0.0
    reasoning: str = ""
    market_analysis: str = ""
    risk_assessment: str = ""
    timestamp: datetime = datetime.now()


class MarketData(BaseModel):
    """Market data for a token pair."""
    token_in: str
    token_out: str
    price: str = ""
    volume_24h: str = ""
    price_change_24h: str = ""
    liquidity: str = ""
    chain_id: int = 1
    timestamp: datetime = datetime.now()


class PortfolioPosition(BaseModel):
    """A position in the portfolio."""
    token: str
    symbol: str
    balance: str
    value_usd: str = ""
    chain_id: int = 1


class TradeHistory(BaseModel):
    """Collection of trade results."""
    trades: List[TradeResult] = []
    total_trades: int = 0
    total_volume_usd: float = 0.0
