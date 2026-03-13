import argparse
import os
import json
import time
from datetime import datetime
from execution.broker import AlpacaBroker


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def run_dashboard(refresh_seconds: int = 30, live: bool = False):
    broker = AlpacaBroker(live=live)
    label  = "LIVE TRADING DASHBOARD" if live else "PAPER TRADING DASHBOARD"

    while True:
        clear()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"{'='*55}")
        print(f"  {label}  |  {now}")
        print(f"{'='*55}")

        acc = broker.get_account()
        print(f"\n  Portfolio Value : ${acc['portfolio_value']:>12,.2f}")
        print(f"  Cash            : ${acc['cash']:>12,.2f}")
        print(f"  Buying Power    : ${acc['buying_power']:>12,.2f}")

        positions = broker.get_positions()
        print(f"\n  OPEN POSITIONS ({len(positions)})")
        print(f"  {'Symbol':<8} {'Qty':>6} {'Entry':>8} {'P&L':>10} {'Side':<6}")
        print(f"  {'-'*42}")
        if positions:
            for sym, p in positions.items():
                pnl_str = f"${p['unrealized_pl']:+,.2f}"
                print(f"  {sym:<8} {p['qty']:>6} "
                      f"${p['avg_entry_price']:>7.2f} "
                      f"{pnl_str:>10} {p['side']:<6}")
        else:
            print("  No open positions")

        orders = broker.get_open_orders()
        print(f"\n  OPEN ORDERS ({len(orders)})")
        if orders:
            for o in orders:
                print(f"  {o['side'].upper():<5} {o['qty']:>6} {o['symbol']}")
        else:
            print("  No open orders")

        if os.path.exists("logs/trader_state.json"):
            with open("logs/trader_state.json") as f:
                state = json.load(f)
            print(f"\n  Last run: {state.get('last_run', 'N/A')}")

        print(f"\n  Refreshing every {refresh_seconds}s... (Ctrl+C to exit)")
        time.sleep(refresh_seconds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trading dashboard")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Connect to the live Alpaca account instead of paper trading",
    )
    args = parser.parse_args()
    run_dashboard(live=args.live)
