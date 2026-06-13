# 🦄 Uniswap AI Trading Agent

AI-powered trading agent for Uniswap — analyze markets, get quotes, and execute swaps with LLM-driven decision making.

## Features

- **AI Trading Agent** — LLM-powered analysis of market conditions and trade recommendations
- **Uniswap Trading API** — Direct integration with Uniswap's Trading API (quotes, approvals, swaps)
- **Multi-Chain** — Supports Ethereum, Base, Arbitrum, Optimism, and Polygon
- **Web Dashboard** — Real-time monitoring of trades, portfolio, and agent decisions
- **CLI Interface** — Full command-line access for scripting and automation
- **Dry Run Mode** — Test strategies without risking real funds
- **Trading Strategies** — Pre-built strategies (DCA, momentum, mean reversion, arbitrage)
- **Permit2 Integration** — Proper token approval flow via Permit2

## Architecture

```
tradingagent/
├── app/
│   ├── main.py              # FastAPI application
│   ├── config.py            # Configuration & environment
│   ├── agent/
│   │   ├── trading_agent.py # AI agent (LLM + Uniswap API)
│   │   └── strategies.py    # Trading strategy templates
│   ├── trading/
│   │   ├── uniswap_api.py   # Uniswap Trading API client
│   │   ├── wallet.py        # Wallet & chain management
│   │   └── models.py        # Pydantic data models
│   └── dashboard/
│       └── routes.py        # REST API endpoints
├── static/                  # Web dashboard (HTML/CSS/JS)
├── cli.py                   # CLI entry point
└── requirements.txt
```

## Quick Start

### 1. Install dependencies

```bash
cd tradingagent
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your API keys and wallet
```

Required environment variables:
- `UNISWAP_API_KEY` — Get from [Uniswap Developer Dashboard](https://developers.uniswap.org/dashboard)
- `PRIVATE_KEY` — Your wallet private key (hex, without 0x prefix)
- `RPC_URL` — JSON-RPC endpoint (Alchemy, Infura, etc.)
- `OPENAI_API_KEY` — For AI agent functionality

### 3. Run

**Web Dashboard:**
```bash
python cli.py serve
# Open http://localhost:8000
```

**CLI:**
```bash
python cli.py status          # Show system status
python cli.py balance          # Check wallet balance
python cli.py quote WETH USDC  # Get a price quote
python cli.py swap WETH USDC 1 # Execute a swap (dry run)
python cli.py chat             # Interactive AI chat
python cli.py strategies       # List strategies
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/chat` | Chat with AI agent |
| POST | `/api/analyze` | Get agent analysis |
| POST | `/api/quote` | Get price quote |
| POST | `/api/swap` | Execute swap |
| GET | `/api/wallet/balance` | Get wallet balance |
| GET | `/api/wallet/allowance` | Check token allowance |
| POST | `/api/wallet/approve` | Approve token |
| GET | `/api/history` | Trade history |
| GET | `/api/strategies` | List strategies |
| GET | `/api/chains` | Supported chains |
| GET | `/api/tokens` | Known tokens |
| GET | `/api/config` | Current config |
| GET | `/api/status` | System status |

## Uniswap Trading API Flow

The agent uses the 3-step Uniswap Trading API:

1. **Check Approval** — Verify Permit2 allowance for the input token
2. **Get Quote** — Fetch executable quote with routing (CLASSIC, DUTCH_V2, etc.)
3. **Execute Swap** — Sign and send the transaction

Supports all Uniswap routing types: CLASSIC, DUTCH_V2, DUTCH_V3, PRIORITY, LIMIT_ORDER, and more.

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `CHAIN_ID` | `1` | EVM chain ID |
| `MAX_TRADE_SIZE_USD` | `100` | Maximum trade size |
| `SLIPPAGE_TOLERANCE` | `0.5` | Slippage tolerance % |
| `DRY_RUN` | `true` | Disable real transactions |
| `MODEL` | `gpt-4o` | LLM model |

## Supported Chains

| Chain | ID | Router Address |
|-------|-----|----------------|
| Ethereum | 1 | `0x66a9893c...` |
| Base | 8453 | `0x6ff5693b...` |
| Arbitrum | 42161 | `0xe6c07c56...` |
| Optimism | 10 | `0x851116d9...` |
| Polygon | 137 | `0x1095692a...` |

## Safety

- **DRY_RUN=true** by default — no real transactions until you explicitly enable
- **Max trade size** limit prevents oversized trades
- **Slippage protection** on every trade
- **Confirmation gates** for live mode execution

## Disclaimer

This software is for educational purposes. Trading cryptocurrency involves significant risk. Never trade with funds you cannot afford to lose. The AI agent's recommendations are not financial advice.

## License

MIT
