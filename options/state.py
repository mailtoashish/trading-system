"""
OptionsState
------------
Persists open option positions to disk so the trader can recover gracefully
after a restart without losing track of what's been traded.

State file: logs/options_state.json
Schema:
{
  "option_positions": {
    "AAPL": [
      {
        "contract_symbol": "AAPL  260320C00200000",
        "strategy":        "CoveredCall",
        "option_type":     "call",
        "side":            "sell",
        "qty":             2,
        "strike":          200.0,
        "entry_date":      "2026-02-21",
        "expiration_date": "2026-03-20"
      },
      ...
    ]
  },
  "last_run": "2026-02-21T15:45:00"
}
"""
import json
import os
from datetime import datetime, date
from typing import Optional

STATE_FILE = "logs/options_state.json"
os.makedirs("logs", exist_ok=True)


class OptionsState:
    def __init__(self):
        self.option_positions: dict = {}  # symbol → list of position dicts
        self.last_run = None  # type: Optional[str]
        self._load()

    # ------------------------------------------------------------------ #
    #  Persistence                                                         #
    # ------------------------------------------------------------------ #

    def _save(self):
        state = {
            "option_positions": self.option_positions,
            "last_run":         datetime.now().isoformat(timespec="seconds"),
        }
        with open(STATE_FILE, "w") as f:
            json.dump(state, f, indent=2)

    def _load(self):
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE) as f:
                state = json.load(f)
            self.option_positions = state.get("option_positions", {})
            self.last_run = state.get("last_run")
            print(f"Options state loaded (last run: {self.last_run})")
        else:
            print("No options state file, starting fresh")

    # ------------------------------------------------------------------ #
    #  Position management                                                 #
    # ------------------------------------------------------------------ #

    def add_position(self, symbol: str, position: dict):
        """Record a newly opened option position."""
        self.option_positions.setdefault(symbol, []).append(position)
        self._save()

    def remove_position(self, symbol: str, contract_symbol: str):
        """Remove a closed option position by contract symbol."""
        positions = self.option_positions.get(symbol, [])
        self.option_positions[symbol] = [
            p for p in positions if p["contract_symbol"] != contract_symbol
        ]
        if not self.option_positions[symbol]:
            del self.option_positions[symbol]
        self._save()

    def get_positions(self, symbol: str) -> list:
        """All open option positions for a given underlying."""
        return self.option_positions.get(symbol, [])

    def get_all_positions(self) -> dict:
        return self.option_positions

    def get_expiring(self, within_dte: int = 5) -> list:
        """
        Return all positions whose expiration_date is within *within_dte*
        calendar days from today.  Used to trigger pre-expiry closes.
        """
        today = date.today()
        expiring = []
        for symbol, positions in self.option_positions.items():
            for pos in positions:
                try:
                    exp = datetime.strptime(pos["expiration_date"], "%Y-%m-%d").date()
                    dte = (exp - today).days
                    if dte <= within_dte:
                        expiring.append({**pos, "underlying": symbol, "dte": dte})
                except Exception:
                    pass
        return expiring

    def mark_last_run(self):
        self.last_run = datetime.now().isoformat(timespec="seconds")
        self._save()
