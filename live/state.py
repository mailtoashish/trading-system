import json
import os
from datetime import datetime

STATE_FILE = "logs/trader_state.json"
os.makedirs("logs", exist_ok=True)


class TraderState:
    """
    Persists current positions and signals to disk.
    On restart, the trader picks up where it left off
    rather than treating everything as a fresh start.
    """

    def __init__(self):
        self.positions = {}
        self.last_run = None
        self.load()

    def save(self):
        state = {
            "positions": self.positions,
            "last_run":  datetime.now().isoformat()
        }
        with open(STATE_FILE, "w") as f:
            json.dump(state, f, indent=2)

    def load(self):
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE) as f:
                state = json.load(f)
            self.positions = state.get("positions", {})
            self.last_run = state.get("last_run")
            print(f"State loaded (last run: {self.last_run})")
        else:
            print("No state file found, starting fresh")

    def get_position(self, symbol: str) -> int:
        return self.positions.get(symbol, 0)

    def set_position(self, symbol: str, signal: int):
        self.positions[symbol] = signal
        self.save()
