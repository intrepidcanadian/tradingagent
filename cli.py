#!/usr/bin/env python3
"""
CLI interface for the Uniswap AI Trading Agent.

Usage:
    python cli.py serve       — Start the web dashboard server
    python cli.py chat        — Interactive chat with the AI agent
    python cli.py quote       — Get a price quote
    python cli.py swap        — Execute a swap
    python cli.py balance     — Check wallet balance
    python cli.py status      — Show system status
    python cli.py strategies  — List trading strategies
"""

import asyncio
import logging
import typer
import uvicorn
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt

from app.config import settings, CHAINS, KNOWN_TOKENS
from app.agent.trading_agent import agent
from app.trading.wallet import wallet
from app.trading.models import TradeRequest, TradeAction
from app.agent.strategies import list_strategies

logging.basicConfig(level=logging.WARNING)
console = Console()
app = typer.Typer(
    name="uniswap-ai-agent",
    help="🦄 Uniswap AI Trading Agent — AI-powered DeFi trading",
    add_completion=False,
)


def print_banner():
    console.print(Panel.fit(
        "[bold magenta]🦄 Uniswap AI Trading Agent[/bold magenta]\n"
        f"Chain: {CHAINS.get(settings.chain_id, {}).get('name', 'Unknown')} | "
        f"Mode: {'DRY RUN' if settings.dry_run else 'LIVE'} | "
        f"Wallet: {wallet.address or 'Not configured'}",
        border_style="magenta",
    ))


@app.command()
def serve(host: str = "0.0.0.0", port: int = 8000):
    """Start the web dashboard server."""
    print_banner()
    console.print(f"\n🌐 Dashboard: [bold cyan]http://{host}:{port}[/bold cyan]\n")
    uvicorn.run("app.main:app", host=host, port=port, reload=True)


@app.command()
def chat():
    """Interactive chat with the AI trading agent."""
    print_banner()
    console.print("\n💬 Type your message (or 'quit' to exit)\n")

    while True:
        msg = Prompt.ask("[bold cyan]You[/bold cyan]")
        if msg.lower() in ("quit", "exit", "q"):
            console.print("[dim]Goodbye! 👋[/dim]")
            break

        with console.status("[bold magenta]Agent thinking...[/bold magenta]"):
            response = asyncio.run(agent.chat(msg))

        console.print(f"\n[bold magenta]🤖 Agent:[/bold magenta]\n{response}\n")


@app.command()
def quote(
    token_in: str = typer.Argument("WETH", help="Input token (symbol or address)"),
    token_out: str = typer.Argument("USDC", help="Output token (symbol or address)"),
    amount: str = typer.Argument("1", help="Amount to quote"),
    chain_id: int = typer.Option(1, help="Chain ID"),
):
    """Get a price quote for a token pair."""
    print_banner()

    with console.status("[bold magenta]Getting quote...[/bold magenta]"):
        result = asyncio.run(agent.get_price(token_in, token_out, amount, chain_id))

    if result["status"] == "ok":
        q = result["quote"]
        routing = q.get("routing", "CLASSIC")

        if routing == "CLASSIC" or not routing:
            amount_out = q.get("quote", {}).get("output", {}).get("amount", "—")
        else:
            outputs = q.get("quote", {}).get("orderInfo", {}).get("outputs", [])
            amount_out = outputs[0]["startAmount"] if outputs else "—"

        table = Table(title="Quote Result")
        table.add_column("Field", style="cyan")
        table.add_column("Value", style="white")
        table.add_row("Token In", token_in)
        table.add_row("Token Out", token_out)
        table.add_row("Amount In", amount)
        table.add_row("Amount Out", str(amount_out))
        table.add_row("Routing", routing)
        table.add_row("Gas", str(q.get("gas", "—")))
        console.print(table)
    else:
        console.print(f"[red]❌ Error: {result.get('error', 'Unknown')}[/red]")


@app.command()
def swap(
    token_in: str = typer.Argument("WETH", help="Input token"),
    token_out: str = typer.Argument("USDC", help="Output token"),
    amount: str = typer.Argument("1", help="Amount"),
    chain_id: int = typer.Option(1, help="Chain ID"),
    slippage: float = typer.Option(0.5, help="Slippage tolerance %"),
):
    """Execute a swap (respects DRY_RUN setting)."""
    print_banner()

    trade = TradeRequest(
        token_in=token_in,
        token_out=token_out,
        amount=amount,
        chain_id=chain_id,
        slippage=slippage,
        action=TradeAction.SWAP,
    )

    with console.status("[bold magenta]Executing swap...[/bold magenta]"):
        result = asyncio.run(agent.execute_trade(trade))

    table = Table(title=f"Swap Result — {result.status.value}")
    table.add_column("Field", style="cyan")
    table.add_column("Value", style="white")
    table.add_row("ID", result.id)
    table.add_row("Status", result.status.value)
    table.add_row("From", result.token_in)
    table.add_row("To", result.token_out)
    table.add_row("Amount In", result.amount_in)
    table.add_row("Amount Out", result.amount_out or "—")
    table.add_row("Routing", result.routing)
    table.add_row("TX Hash", result.tx_hash or "—")
    if result.error:
        table.add_row("Error", f"[red]{result.error}[/red]")
    console.print(table)


@app.command()
def balance(token: str = typer.Argument(None, help="Token address (omit for native)")):
    """Check wallet balance."""
    print_banner()
    result = wallet.get_balance(token)

    if "error" in result:
        console.print(f"[red]❌ {result['error']}[/red]")
    else:
        bal = float(result["balance"])
        console.print(f"\n👛 [bold]{result.get('address', 'Unknown')}[/bold]")
        console.print(f"   Balance: [bold green]{bal:.6f} {result['symbol']}[/bold green]")
        console.print(f"   Chain: {CHAINS.get(result.get('chain_id', 1), {}).get('name', 'Unknown')}\n")


@app.command()
def status():
    """Show system status."""
    print_banner()
    history = agent.get_history()

    table = Table(title="System Status")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="white")
    table.add_row("Chain", CHAINS.get(settings.chain_id, {}).get("name", "Unknown"))
    table.add_row("Chain ID", str(settings.chain_id))
    table.add_row("Wallet", wallet.address or "Not configured")
    table.add_row("Mode", "DRY RUN" if settings.dry_run else "LIVE")
    table.add_row("Max Trade Size", f"${settings.max_trade_size_usd}")
    table.add_row("Slippage", f"{settings.slippage_tolerance}%")
    table.add_row("Model", settings.model)
    table.add_row("Total Trades", str(history["total_trades"]))
    table.add_row("Completed", str(history["completed"]))
    table.add_row("Failed", str(history["failed"]))
    table.add_row("Dry Runs", str(history["dry_runs"]))
    console.print(table)


@app.command()
def strategies():
    """List available trading strategies."""
    print_banner()
    strats = list_strategies()

    table = Table(title="Available Strategies")
    table.add_column("#", style="dim")
    table.add_column("Strategy", style="bold magenta")
    table.add_column("Description", style="white")

    for i, s in enumerate(strats, 1):
        table.add_row(str(i), s["name"], s["description"])

    console.print(table)


if __name__ == "__main__":
    app()
