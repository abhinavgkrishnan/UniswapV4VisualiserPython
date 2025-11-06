# Active Liquidity Visualization (Uniswap Style)
# Calculates cumulative active liquidity at each tick

import pandas as pd
import matplotlib.pyplot as plt
import json

# Configuration
csv_file = '2c79f0fa32e520c97688776ba0a655f43d57bcdc35772785052d7cc3d084cb9d_liq.csv'  # Update path
json_file = '2c79f0fa32e520c97688776ba0a655f43d57bcdc35772785052d7cc3d084cb9d.json'   # Update path
ACTIVE_TICK = 30876
ZOOM_RANGE = 5000  # Ticks to show on each side

# Load data
df = pd.read_csv(csv_file)
with open(json_file, 'r') as f:
    pool_state = json.load(f)

# Get current liquidity and tick spacing
current_liquidity = pool_state['liquidity']
tick_spacing = pool_state['pool_config']['tickSpacing']
current_tick = pool_state['tick']

print(f"Current Tick: {current_tick}")
print(f"Current Liquidity: {current_liquidity:,}")
print(f"Tick Spacing: {tick_spacing}")

# Sort by tick
df = df.sort_values('tick_lower').reset_index(drop=True)

# Create a dictionary for quick lookup
tick_dict = {row['tick_lower']: row for _, row in df.iterrows()}

# Calculate the active tick (closest initializable tick to current)
active_tick_idx = (current_tick // tick_spacing) * tick_spacing

# Generate tick range around active tick
min_tick = active_tick_idx - ZOOM_RANGE
max_tick = active_tick_idx + ZOOM_RANGE

# Create list to store processed ticks
processed_ticks = []

# Process ticks BELOW active tick (going backwards)
previous_ticks = []
liquidity_active = current_liquidity

# Start from active tick and go backwards
for i in range(active_tick_idx, min_tick - tick_spacing, -tick_spacing):
    tick_data = tick_dict.get(i)
    
    tick_info = {
        'tick': i,
        'liquidity_active': liquidity_active,
        'liquidity_net': float(tick_data['liq_net']) if tick_data is not None else 0,
        'is_current': (i == active_tick_idx)
    }
    previous_ticks.append(tick_info)
    
    # When going backwards, we SUBTRACT liquidity_net
    if tick_data is not None:
        liquidity_active = liquidity_active - float(tick_data['liq_net'])

# Reverse previous ticks so they're in ascending order
previous_ticks.reverse()

# Process ACTIVE tick
active_tick_info = {
    'tick': active_tick_idx,
    'liquidity_active': current_liquidity,
    'liquidity_net': float(tick_dict.get(active_tick_idx, {}).get('liq_net', 0)),
    'is_current': True
}

# Process ticks ABOVE active tick (going forwards)
subsequent_ticks = []
liquidity_active = current_liquidity

# If active tick is initialized, add its liquidity_net
if active_tick_idx in tick_dict:
    liquidity_active = liquidity_active + float(tick_dict[active_tick_idx]['liq_net'])

# Start from next tick after active and go forwards
for i in range(active_tick_idx + tick_spacing, max_tick + tick_spacing, tick_spacing):
    tick_data = tick_dict.get(i)
    
    tick_info = {
        'tick': i,
        'liquidity_active': liquidity_active,
        'liquidity_net': float(tick_data['liq_net']) if tick_data is not None else 0,
        'is_current': False
    }
    subsequent_ticks.append(tick_info)
    
    # When going forwards, we ADD liquidity_net
    if tick_data is not None:
        liquidity_active = liquidity_active + float(tick_data['liq_net'])

# Combine all ticks
all_ticks = previous_ticks + [active_tick_info] + subsequent_ticks

# Convert to DataFrame for easier plotting
df_active = pd.DataFrame(all_ticks)
df_active['liquidity_active'] = df_active['liquidity_active'].astype(float)

# Create the plot (Uniswap style)
fig, ax = plt.subplots(figsize=(16, 7))

# Create bar colors (current tick in different color)
colors = ['#F51E87' if is_current else '#2172E5' for is_current in df_active['is_current']]

# Plot bars (scale liquidity by 1e18 for display)
bars = ax.bar(df_active['tick'], df_active['liquidity_active'] / 1e18,
              width=tick_spacing * 0.8, color=colors, alpha=0.8, edgecolor='navy', linewidth=0.3)

# Mark current tick with vertical line
ax.axvline(x=current_tick, color='red', linestyle='--', linewidth=2, 
           label=f'Current Tick: {current_tick:,}', alpha=0.7, zorder=5)

# Styling
ax.set_xlabel('Tick', fontsize=13, fontweight='bold')
ax.set_ylabel('Active Liquidity (× 10¹⁸)', fontsize=13, fontweight='bold')
ax.set_title(f'Active Liquidity Distribution\n(±{ZOOM_RANGE:,} ticks from current price)', 
             fontsize=15, fontweight='bold')
ax.grid(axis='y', alpha=0.3, linestyle='--')
ax.legend(fontsize=11, loc='upper right')

# Format y-axis
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x:,.0f}'))

plt.tight_layout()
plt.show()

# Print statistics
print(f"\n{'='*60}")
print(f"ACTIVE LIQUIDITY STATISTICS")
print(f"{'='*60}")
print(f"Tick Range: {min_tick:,} to {max_tick:,}")
print(f"Number of Ticks Displayed: {len(df_active)}")
print(f"Current Active Liquidity: {current_liquidity:,}")
print(f"Max Active Liquidity: {df_active['liquidity_active'].max():,.0f}")
print(f"Min Active Liquidity: {df_active['liquidity_active'].min():,.0f}")
print(f"Avg Active Liquidity: {df_active['liquidity_active'].mean():,.0f}")

# Show top 5 ticks by active liquidity
print(f"\n{'='*60}")
print(f"TOP 5 TICKS BY ACTIVE LIQUIDITY")
print(f"{'='*60}")
top_5 = df_active.nlargest(5, 'liquidity_active')
for _, row in top_5.iterrows():
    status = "← CURRENT" if row['is_current'] else ""
    print(f"Tick {row['tick']:>7,} | Active Liq: {row['liquidity_active']:>15,.0f} {status}")

print(f"\n{'='*60}")

# Optional: Save processed data
df_active.to_csv('active_liquidity.csv', index=False)