"""
ML-Based Demand Forecasting Test
=================================
Generates realistic sales history with seasonality and trends,
then uses advanced ML techniques to forecast annual demand.

No predefined demand values - everything is calculated from time series data!
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from forecaster import DemandForecaster
import csv


def generate_realistic_sales_data(item_name, start_date, days=365, base_daily_demand=20, 
                                  trend_percent=0, seasonality_strength=0, randomness=0.3):
    """
    Generate realistic sales data with:
    - Trends (upward/downward)
    - Seasonality (weekly/monthly patterns)
    - Random noise
    
    Args:
        item_name: Name of medical item
        start_date: Start date for sales data
        days: Number of days to generate
        base_daily_demand: Average daily sales
        trend_percent: Trend percentage per month (-20 to +20)
        seasonality_strength: 0 to 1 (0 = none, 1 = strong)
        randomness: 0 to 1 (variance multiplier)
    """
    sales_dates = []
    sales_quantities = []
    
    current_date = datetime.strptime(start_date, '%Y-%m-%d')
    
    for day in range(days):
        # Trend component (increases/decreases over time)
        trend = base_daily_demand * (trend_percent / 100) * (day / 30)
        
        # Seasonality components
        day_of_week = current_date.weekday()
        weekly_pattern = 1 + seasonality_strength * 0.3 * np.sin(2 * np.pi * day_of_week / 7)
        
        month = current_date.month
        monthly_pattern = 1 + seasonality_strength * 0.2 * np.sin(2 * np.pi * month / 12)
        
        # Random noise
        noise = np.random.normal(1, randomness)
        
        # Calculate demand for this day
        daily_quantity = (base_daily_demand + trend) * weekly_pattern * monthly_pattern * noise
        daily_quantity = max(0, int(np.round(daily_quantity)))
        
        # Sometimes no sales (realistic pattern)
        if np.random.random() < 0.1:  # 10% chance of no sale
            daily_quantity = 0
        
        if daily_quantity > 0:
            sales_dates.append(current_date.strftime('%Y-%m-%d'))
            sales_quantities.append(daily_quantity)
        
        current_date += timedelta(days=1)
    
    return pd.DataFrame({
        'date': sales_dates,
        'item_name': item_name,
        'quantity_sold': sales_quantities
    })


def main():
    print("=" * 90)
    print("ML-BASED DEMAND FORECASTING WITH SEASONALITY AND TREND ANALYSIS")
    print("=" * 90)
    
    # Generate sales data for 5 different medical items with different patterns
    items_config = [
        {
            'name': 'Paracetamol 500mg',
            'base_demand': 20,
            'trend': 5,           # 5% monthly increase
            'seasonality': 0.6,   # Moderate seasonality
            'randomness': 0.2     # 20% variance
        },
        {
            'name': 'Ibuprofen 400mg',
            'base_demand': 15,
            'trend': -2,          # Slight decline
            'seasonality': 0.4,   # Mild seasonality
            'randomness': 0.25
        },
        {
            'name': 'Amoxicillin 500mg',
            'base_demand': 10,
            'trend': 8,           # Strong uptrend
            'seasonality': 0.7,   # Strong seasonality
            'randomness': 0.3
        },
        {
            'name': 'Cetirizine 10mg',
            'base_demand': 12,
            'trend': -1,
            'seasonality': 0.8,   # Very strong seasonality (allergy patterns)
            'randomness': 0.25
        },
        {
            'name': 'Vitamin C 500mg',
            'base_demand': 25,
            'trend': 10,          # High growth
            'seasonality': 0.5,
            'randomness': 0.2
        }
    ]
    
    # Generate sales history
    print("\n[1] GENERATING REALISTIC SALES DATA...")
    print("-" * 90)
    
    all_sales = []
    for config in items_config:
        sales_data = generate_realistic_sales_data(
            item_name=config['name'],
            start_date='2024-03-16',
            days=365,
            base_daily_demand=config['base_demand'],
            trend_percent=config['trend'],
            seasonality_strength=config['seasonality'],
            randomness=config['randomness']
        )
        all_sales.append(sales_data)
        
        print(f"\n[OK] {config['name']}")
        print(f"  - Total transactions: {len(sales_data)}")
        print(f"  - Date range: {sales_data['date'].min()} to {sales_data['date'].max()}")
        print(f"  - Total quantity sold: {sales_data['quantity_sold'].sum()} units")
        print(f"  - Daily avg: {sales_data['quantity_sold'].mean():.2f} units")
        print(f"  - Config: Trend={config['trend']}%, Seasonality={config['seasonality']}, Noise={config['randomness']}")
    
    # Combine all sales data
    sales_history = pd.concat(all_sales, ignore_index=True)
    
    # Save to CSV for inspection
    sales_csv_path = 'generated_sales_history.csv'
    sales_history.to_csv(sales_csv_path, index=False)
    print(f"\n[OK] Sales history saved to: {sales_csv_path}")
    
    # Run forecasting
    print("\n" + "=" * 90)
    print("[2] ML-BASED DEMAND FORECASTING")
    print("=" * 90)
    
    forecaster = DemandForecaster(sales_history)
    forecasts = forecaster.forecast_all_items(method='simple')
    
    # Display detailed results
    print("\nFORECAST RESULTS (Per Item):")
    print("-" * 90)
    
    for idx, row in forecasts.iterrows():
        print(f"\n[ITEM] {row['item_name'].upper()}")
        print(f"   |")
        print(f"   +- Annual Demand Forecast: {row['annual_demand_forecast']:.0f} units")
        print(f"   +- Daily Average: {row['daily_average']:.2f} units/day")
        print(f"   +- Confidence Range: {row['confidence_lower']:.0f} - {row['confidence_upper']:.0f}")
        print(f"   |")
        print(f"   +- Moving Average Methods:")
        print(f"   |  +- Simple MA (30d): {row['methods_used']['sma_30']:.2f} units/day")
        print(f"   |  +- Weighted MA (30d): {row['methods_used']['wma_30']:.2f} units/day")
        print(f"   |  +- Exponential MA (30d): {row['methods_used']['ema_30']:.2f} units/day")
        print(f"   |  +- Ensemble Average: {row['methods_used']['ensemble']:.2f} units/day")
        print(f"   |")
        print(f"   +- Trend Analysis:")
        print(f"   |  +- Direction: {row['trend']}")
        print(f"   |  +- Strength: {row['trend_strength']:.3f}")
        print(f"   |  +- Growth Rate: {row['trend_percentage_growth']:.2f}%/day")
        print(f"   |")
        print(f"   +- Seasonality Analysis:")
        print(f"   |  +- Type: {row['seasonality_type']}")
        print(f"   |  +- Strength: {row['seasonality_strength']:.3f}")
        print(f"   |  +- Adjustment Factor: {row['seasonality_factor']:.3f}")
        print(f"   |")
        print(f"   +- Model Performance:")
        print(f"   |  +- Forecast Accuracy: {row['forecast_accuracy']:.2f}%")
        print(f"   |  +- Historical Std Dev: {row['demand_std']:.2f}")
        print(f"   |  +- Historical Average: {row['historical_average']:.2f} units/day")
        print(f"   |")
        print(f"   +- Model: {row['model']}")
    
    # Create optimization-ready CSV without predefined demand
    print("\n" + "=" * 90)
    print("[3] CREATING OPTIMIZATION-READY DATA")
    print("=" * 90)
    
    optimization_data = []
    for idx, forecast in forecasts.iterrows():
        optimization_data.append({
            'item_id': f'MED{idx+1:03d}',
            'item_name': forecast['item_name'],
            'current_stock': np.random.randint(50, 500),
            'unit_cost': np.random.uniform(5, 100),
            'ordering_cost': 50,
            'holding_cost': 0.2,
            'demand': forecast['annual_demand_forecast'],  # ← ML-Forecasted demand (NO PREDEFINED!)
            'expiry_date': '2025-12-31'
        })
    
    opt_csv_path = 'optimization_data_ml_forecasted.csv'
    df_opt = pd.DataFrame(optimization_data)
    df_opt.to_csv(opt_csv_path, index=False)
    
    print(f"\n[OK] Optimization-ready data saved to: {opt_csv_path}")
    print(f"[OK] All demand values calculated from ML forecasting (NOT hardcoded!)")
    
    # Display optimization data
    print("\nOPTIMIZATION INPUT DATA (No Predefined Demand):")
    print("-" * 90)
    print(df_opt.to_string(index=False))
    
    # Summary
    print("\n" + "=" * 90)
    print("SUMMARY")
    print("=" * 90)
    print(f"\n[OK] Generated {len(sales_history)} sales transactions")
    print(f"[OK] Analyzed {len(forecasts)} medical items")
    print(f"[OK] Applied ML techniques: 3x Moving Averages + Trend + Seasonality")
    print(f"[OK] No hardcoded demand values - all calculated from data!")
    print(f"\nFiles created:")
    print(f"  1. {sales_csv_path} - Raw sales history with seasonality & trends")
    print(f"  2. {opt_csv_path} - Ready for inventory optimization")
    print("\nYou can now use the optimization_data_ml_forecasted.csv with the optimizer!")
    print("=" * 90)


if __name__ == '__main__':
    main()
