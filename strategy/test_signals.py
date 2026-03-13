import matplotlib.pyplot as plt
from data.pipeline import run_pipeline
from strategy.mean_reversion import MeanReversionStrategy
from strategy.momentum import MomentumStrategy
from strategy.combined import CombinedStrategy

# Load data
data = run_pipeline(symbols=["AAPL"], use_cache=True)
df = data["AAPL"]

# Generate signals
mr = MeanReversionStrategy(lookback=20, entry_z=1.5, exit_z=0.5)
mom = MomentumStrategy(fast_window=10, slow_window=50)
combined = CombinedStrategy(mode="agree")

mr_sig = mr.generate_signals(df)
mom_sig = mom.generate_signals(df)
com_sig = combined.generate_signals(df)

# Plot
fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)

axes[0].plot(df["date"], df["close"], label="Close Price", color="black")
axes[0].set_title("AAPL Close Price")

for ax, sig, title in zip(axes[1:], [mr_sig, mom_sig, com_sig],
                          ["Mean Reversion Signal", "Momentum Signal", "Combined Signal"]):
    ax.plot(df["date"], sig, label=title, drawstyle="steps-post")
    ax.axhline(0, color="gray", linestyle="--", linewidth=0.5)
    ax.set_ylim(-1.5, 1.5)
    ax.set_title(title)
    ax.legend()

plt.tight_layout()
plt.savefig("signals_preview.png", dpi=150)
plt.show()
print("Saved signals_preview.png")
