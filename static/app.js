/**
 * Uniswap AI Trading Agent — Dashboard JS
 */

const API = '/api';

// ── Initialization ─────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
    loadStatus();
    loadHistory();
    loadStrategies();
    // Auto-refresh every 30s
    setInterval(() => { loadStatus(); loadHistory(); }, 30000);
});

// Enter key in chat
document.getElementById('chatInput').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendChat();
});

// ── API helpers ────────────────────────────────────────────────

async function api(method, path, body = null) {
    const opts = {
        method,
        headers: { 'Content-Type': 'application/json' },
    };
    if (body) opts.body = JSON.stringify(body);

    try {
        const res = await fetch(`${API}${path}`, opts);
        if (!res.ok) {
            const err = await res.json().catch(() => ({ detail: res.statusText }));
            throw new Error(err.detail || 'Request failed');
        }
        return await res.json();
    } catch (e) {
        console.error(`API ${method} ${path}:`, e);
        throw e;
    }
}

// ── Status ─────────────────────────────────────────────────────

async function loadStatus() {
    try {
        const status = await api('GET', '/status');
        const dot = document.querySelector('.status-dot');
        const text = document.getElementById('statusText');
        const badge = document.getElementById('modeBadge');
        const chainPill = document.getElementById('chainPill');

        dot.className = 'status-dot connected';
        text.textContent = status.wallet_connected ? 'Connected' : 'No Wallet';
        badge.textContent = status.dry_run ? 'DRY RUN' : 'LIVE';
        badge.className = status.dry_run ? 'badge' : 'badge live';
        chainPill.textContent = `⛓ ${status.chain}`;

        document.getElementById('footerMode').textContent = status.dry_run ? 'Dry Run Mode' : 'Live Mode';
        document.getElementById('footerChain').textContent = status.chain;

        // Wallet
        if (status.wallet_address) {
            document.getElementById('walletAddr').textContent = truncateAddr(status.wallet_address);
            refreshBalance();
        }
    } catch (e) {
        const dot = document.querySelector('.status-dot');
        dot.className = 'status-dot error';
        document.getElementById('statusText').textContent = 'Error';
    }
}

// ── Chat ───────────────────────────────────────────────────────

async function sendChat() {
    const input = document.getElementById('chatInput');
    const msg = input.value.trim();
    if (!msg) return;

    // Add user message
    addMessage('user', msg);
    input.value = '';

    // Show loading
    const loadingEl = addMessage('agent', '🤔 Thinking...', true);

    try {
        const result = await api('POST', '/chat', { message: msg });
        loadingEl.remove();
        addMessage('agent', formatResponse(result.response));
    } catch (e) {
        loadingEl.remove();
        addMessage('agent', `❌ Error: ${e.message}`);
    }

    // Refresh history after chat
    loadHistory();
}

function addMessage(role, content, isLoading = false) {
    const container = document.getElementById('chatMessages');
    const el = document.createElement('div');
    el.className = `message ${role}${isLoading ? ' loading' : ''}`;
    el.innerHTML = `<p>${content}</p>`;
    container.appendChild(el);
    container.scrollTop = container.scrollHeight;
    return el;
}

function formatResponse(text) {
    // Basic markdown-like formatting
    return text
        .replace(/```(\w+)?\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>')
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/\n/g, '<br>');
}

// ── Quick Swap ─────────────────────────────────────────────────

async function getQuote() {
    const tokenIn = document.getElementById('tokenIn').value;
    const tokenOut = document.getElementById('tokenOut').value;
    const amount = document.getElementById('swapAmount').value;
    const chainId = parseInt(document.getElementById('swapChain').value);

    const resultEl = document.getElementById('quoteResult');
    resultEl.className = 'quote-result visible';
    resultEl.innerHTML = '📊 Getting quote...';

    try {
        const result = await api('POST', '/quote', {
            token_in: tokenIn,
            token_out: tokenOut,
            amount: amount,
            chain_id: chainId,
        });

        if (result.status === 'ok' && result.quote) {
            const q = result.quote;
            const routing = q.routing || 'CLASSIC';
            let amountOut = '—';

            if (routing === 'CLASSIC' || !routing) {
                amountOut = q.quote?.output?.amount || '—';
            } else {
                const outputs = q.quote?.orderInfo?.outputs;
                amountOut = outputs?.[0]?.startAmount || '—';
            }

            resultEl.className = 'quote-result visible success';
            resultEl.innerHTML = `
                <strong>Quote Ready</strong><br>
                ${amount} ${tokenIn} → ${amountOut} ${tokenOut}<br>
                Routing: <strong>${routing}</strong> | Gas: ${q.gas || 'est.'}
            `;
        } else {
            resultEl.className = 'quote-result visible error';
            resultEl.innerHTML = `❌ ${result.error || 'Failed to get quote'}`;
        }
    } catch (e) {
        resultEl.className = 'quote-result visible error';
        resultEl.innerHTML = `❌ ${e.message}`;
    }
}

async function executeSwap() {
    const tokenIn = document.getElementById('tokenIn').value;
    const tokenOut = document.getElementById('tokenOut').value;
    const amount = document.getElementById('swapAmount').value;
    const chainId = parseInt(document.getElementById('swapChain').value);

    const resultEl = document.getElementById('quoteResult');
    resultEl.className = 'quote-result visible';
    resultEl.innerHTML = '🔄 Executing swap...';

    try {
        const result = await api('POST', '/swap', {
            token_in: tokenIn,
            token_out: tokenOut,
            amount: amount,
            chain_id: chainId,
        });

        if (result.status === 'dry_run') {
            resultEl.className = 'quote-result visible success';
            resultEl.innerHTML = `
                <strong>✅ Dry Run Successful</strong><br>
                ${amount} ${tokenIn} → ${result.amount_out || '?'} ${tokenOut}<br>
                Routing: ${result.routing} | ID: ${result.id}<br>
                <em>No real transaction sent (DRY_RUN=true)</em>
            `;
        } else if (result.status === 'completed') {
            resultEl.className = 'quote-result visible success';
            resultEl.innerHTML = `
                <strong>✅ Swap Completed</strong><br>
                TX: ${result.tx_hash?.slice(0, 20)}...<br>
                Gas: ${result.gas_estimate}
            `;
        } else {
            resultEl.className = 'quote-result visible error';
            resultEl.innerHTML = `❌ ${result.error || 'Swap failed'}`;
        }

        loadHistory();
    } catch (e) {
        resultEl.className = 'quote-result visible error';
        resultEl.innerHTML = `❌ ${e.message}`;
    }
}

// ── Wallet ─────────────────────────────────────────────────────

async function refreshBalance() {
    try {
        const bal = await api('GET', '/wallet/balance');
        if (bal.error) {
            document.getElementById('walletBalance').textContent = 'Not configured';
        } else {
            const display = parseFloat(bal.balance).toFixed(4);
            document.getElementById('walletBalance').textContent = `${display} ${bal.symbol}`;
        }
    } catch (e) {
        document.getElementById('walletBalance').textContent = 'Error';
    }
}

// ── History ────────────────────────────────────────────────────

async function loadHistory() {
    try {
        const history = await api('GET', '/history');

        document.getElementById('totalTrades').textContent = history.total_trades;
        document.getElementById('completedTrades').textContent = history.completed;
        document.getElementById('dryRunTrades').textContent = history.dry_runs;
        document.getElementById('failedTrades').textContent = history.failed;

        const listEl = document.getElementById('historyList');
        if (history.trades.length === 0) {
            listEl.innerHTML = '<div class="empty-state">No trades yet</div>';
            return;
        }

        listEl.innerHTML = history.trades.map(t => `
            <div class="trade-item">
                <div class="trade-header">
                    <span>${t.token_in} → ${t.token_out}</span>
                    <span class="trade-status ${t.status}">${t.status}</span>
                </div>
                <div>Amount: ${t.amount_in} | Out: ${t.amount_out || '—'}</div>
                <div>Routing: ${t.routing || '—'} | ${new Date(t.timestamp).toLocaleString()}</div>
                ${t.tx_hash ? `<div>TX: ${t.tx_hash.slice(0, 16)}...</div>` : ''}
                ${t.error ? `<div style="color:var(--red)">${t.error}</div>` : ''}
            </div>
        `).reverse().join('');

        // Decisions
        const decEl = document.getElementById('decisionsList');
        if (history.decisions && history.decisions.length > 0) {
            decEl.innerHTML = history.decisions.map(d => `
                <div class="decision-item">
                    <div class="trade-header">
                        <span><strong>${d.action.toUpperCase()}</strong></span>
                        <span>${(d.confidence * 100).toFixed(0)}% confidence</span>
                    </div>
                    <div>${d.reasoning || 'No reasoning provided'}</div>
                    ${d.token_in ? `<div>${d.token_in} → ${d.token_out} (${d.amount})</div>` : ''}
                </div>
            `).reverse().join('');
        }
    } catch (e) {
        console.error('Failed to load history:', e);
    }
}

// ── Strategies ─────────────────────────────────────────────────

async function loadStrategies() {
    try {
        const strategies = await api('GET', '/strategies');
        const el = document.getElementById('strategyList');
        el.innerHTML = strategies.map(s => `
            <div class="strategy-item">
                <h3>${s.name}</h3>
                <p>${s.description}</p>
            </div>
        `).join('');
    } catch (e) {
        document.getElementById('strategyList').innerHTML =
            '<div class="empty-state">Failed to load strategies</div>';
    }
}

// ── Helpers ────────────────────────────────────────────────────

function truncateAddr(addr) {
    if (!addr) return '—';
    return `${addr.slice(0, 6)}...${addr.slice(-4)}`;
}
