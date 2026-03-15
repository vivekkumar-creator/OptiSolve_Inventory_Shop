"""
Sales Transaction Parser and Demand Forecasting
Handles historical sales data and calculates demand with seasonality
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from collections import defaultdict


class SalesTransactionParser:
    """Parse historical sales transactions to calculate demand"""
    
    def __init__(self, sales_data):
        """
        Args:
            sales_data: DataFrame with columns: item_name, date, quantity, (optional: unit_cost)
        """
        self.sales_data = sales_data
        self.demand_data = None
    
    def detect_format(self, df):
        """Detect if data is transactional or aggregated"""
        # Check for date/month columns
        date_columns = ['date', 'month', 'transaction_date', 'sale_date', 'period']
        has_date = any(col in df.columns for col in date_columns)
        
        # Check for quantity/sales columns
        qty_columns = ['quantity', 'qty', 'sales', 'units_sold', 'amount']
        has_quantity = any(col in df.columns for col in qty_columns)
        
        if has_date and has_quantity:
            return 'transactional'
        elif 'demand' in df.columns:
            return 'aggregated'
        else:
            return 'unknown'
    
    def parse_transactions(self):
        """Parse transaction-level sales data"""
        df = self.sales_data.copy()
        
        # Standardize column names
        column_mappings = {
            'date': 'transaction_date',
            'month': 'transaction_date',
            'sale_date': 'transaction_date',
            'period': 'transaction_date',
            'quantity': 'qty_sold',
            'qty': 'qty_sold',
            'sales': 'qty_sold',
            'units_sold': 'qty_sold',
            'amount': 'qty_sold'
        }
        
        for old, new in column_mappings.items():
            if old in df.columns and new not in df.columns:
                df.rename(columns={old: new}, inplace=True)
        
        # Parse dates
        if 'transaction_date' in df.columns:
            df['transaction_date'] = pd.to_datetime(df['transaction_date'], errors='coerce')
        
        return df
    
    def calculate_annual_demand(self):
        """Calculate annual demand from historical transactions"""
        df = self.parse_transactions()
        
        # Group by item and sum quantities
        demand_summary = df.groupby('item_name').agg({
            'qty_sold': ['sum', 'mean', 'std', 'count']
        }).reset_index()
        
        demand_summary.columns = ['item_name', 'total_sales', 'avg_sales', 'std_sales', 'num_transactions']
        
        # Calculate annualized demand if data is less than 1 year
        if 'transaction_date' in df.columns:
            date_range_days = (df['transaction_date'].max() - df['transaction_date'].min()).days
            if date_range_days < 365 and date_range_days > 0:
                annualization_factor = 365 / date_range_days
                demand_summary['annual_demand'] = demand_summary['total_sales'] * annualization_factor
            else:
                demand_summary['annual_demand'] = demand_summary['total_sales']
        else:
            demand_summary['annual_demand'] = demand_summary['total_sales']
        
        # Calculate demand standard deviation (for safety stock)
        demand_summary['demand_std'] = demand_summary['std_sales'] * np.sqrt(12)  # Annualized
        demand_summary['demand_std'].fillna(demand_summary['annual_demand'] * 0.2, inplace=True)
        
        return demand_summary


class SeasonalityAnalyzer:
    """Analyze and forecast demand with seasonality"""
    
    def __init__(self, sales_data, country='India'):
        """
        Args:
            sales_data: DataFrame with item_name, transaction_date, qty_sold
            country: Country for festival calendar
        """
        self.sales_data = sales_data
        self.country = country
        self.seasonal_factors = {}
    
    def get_indian_festivals_2026(self):
        """Major Indian festivals and shopping seasons 2026"""
        festivals = {
            # Major festivals
            'Makar Sankranti': '2026-01-14',
            'Republic Day': '2026-01-26',
            'Holi': '2026-03-14',
            'Ram Navami': '2026-04-02',
            'Independence Day': '2026-08-15',
            'Raksha Bandhan': '2026-08-28',
            'Janmashtami': '2026-09-06',
            'Ganesh Chaturthi': '2026-09-17',
            'Navratri Start': '2026-10-13',
            'Dussehra': '2026-10-22',
            'Diwali': '2026-11-11',
            'Christmas': '2026-12-25',
            'New Year': '2026-12-31',
            
            # Shopping seasons
            'Summer Sale': '2026-05-01',
            'Monsoon Sale': '2026-07-01',
            'Festive Season Start': '2026-10-01',
            'Year End Sale': '2026-12-15'
        }
        
        festival_dates = {}
        for name, date_str in festivals.items():
            festival_dates[name] = pd.to_datetime(date_str)
        
        return festival_dates
    
    def calculate_monthly_seasonality(self):
        """Calculate seasonality factors for each month"""
        df = self.sales_data.copy()
        
        if 'transaction_date' not in df.columns:
            return None
        
        # Extract month
        df['month'] = df['transaction_date'].dt.month
        
        # Calculate average sales by month across all items
        monthly_sales = df.groupby(['item_name', 'month'])['qty_sold'].sum().reset_index()
        
        # Calculate overall average
        item_avg = monthly_sales.groupby('item_name')['qty_sold'].mean().to_dict()
        
        # Calculate seasonality factor (month sales / average sales)
        seasonal_factors = {}
        for item in monthly_sales['item_name'].unique():
            item_data = monthly_sales[monthly_sales['item_name'] == item]
            avg_sales = item_avg[item]
            
            factors = {}
            for month in range(1, 13):
                month_sales = item_data[item_data['month'] == month]['qty_sold'].values
                if len(month_sales) > 0 and avg_sales > 0:
                    factors[month] = month_sales[0] / avg_sales
                else:
                    factors[month] = 1.0
            
            seasonal_factors[item] = factors
        
        self.seasonal_factors = seasonal_factors
        return seasonal_factors
    
    def detect_festival_impact(self):
        """Detect sales spikes around festival dates"""
        df = self.sales_data.copy()
        
        if 'transaction_date' not in df.columns:
            return {}
        
        festivals = self.get_indian_festivals_2026()
        festival_impact = defaultdict(dict)
        
        # Check sales 7 days before and after each festival
        for festival_name, festival_date in festivals.items():
            start_date = festival_date - timedelta(days=7)
            end_date = festival_date + timedelta(days=7)
            
            # Filter transactions around festival
            festival_sales = df[
                (df['transaction_date'] >= start_date) & 
                (df['transaction_date'] <= end_date)
            ]
            
            if len(festival_sales) > 0:
                # Compare to normal sales
                normal_sales = df[
                    (df['transaction_date'] < start_date - timedelta(days=30)) &
                    (df['transaction_date'] > start_date - timedelta(days=60))
                ]
                
                if len(normal_sales) > 0:
                    for item in festival_sales['item_name'].unique():
                        festival_qty = festival_sales[festival_sales['item_name'] == item]['qty_sold'].sum()
                        normal_qty = normal_sales[normal_sales['item_name'] == item]['qty_sold'].sum()
                        
                        if normal_qty > 0:
                            impact_factor = festival_qty / (normal_qty / 30 * 14)  # 14-day period
                            festival_impact[item][festival_name] = impact_factor
        
        return dict(festival_impact)
    
    def get_seasonal_adjustment(self, item_name, target_month):
        """Get seasonal adjustment factor for specific item and month"""
        if item_name in self.seasonal_factors:
            return self.seasonal_factors[item_name].get(target_month, 1.0)
        return 1.0
    
    def forecast_demand(self, item_name, base_demand, months_ahead=12, include_festivals=True):
        """
        Forecast demand for next N months
        
        Args:
            item_name: Name of item
            base_demand: Base annual demand
            months_ahead: Number of months to forecast
            include_festivals: Whether to include festival adjustments
        
        Returns:
            List of monthly forecasts
        """
        monthly_demand = base_demand / 12
        forecasts = []
        
        current_month = datetime.now().month
        
        for i in range(months_ahead):
            target_month = (current_month + i - 1) % 12 + 1
            
            # Apply seasonal factor
            seasonal_factor = self.get_seasonal_adjustment(item_name, target_month)
            forecast = monthly_demand * seasonal_factor
            
            # Apply festival factor if applicable
            if include_festivals:
                # Check if this month has major festivals
                festival_months = {10: 1.3, 11: 1.5, 12: 1.2}  # Oct, Nov, Dec (festival season)
                festival_boost = festival_months.get(target_month, 1.0)
                forecast *= festival_boost
            
            forecasts.append({
                'month': target_month,
                'forecast': round(forecast, 2),
                'seasonal_factor': round(seasonal_factor, 2)
            })
        
        return forecasts


class DemandForecaster:
    """Advanced demand forecasting with multiple methods"""
    
    def __init__(self, historical_sales):
        """
        Args:
            historical_sales: List or array of historical demand values
        """
        self.historical_sales = historical_sales
    
    def moving_average(self, periods=3):
        """Simple moving average"""
        if len(self.historical_sales) < periods:
            return np.mean(self.historical_sales)
        
        recent = self.historical_sales[-periods:]
        return np.mean(recent)
    
    def weighted_moving_average(self, periods=3):
        """Weighted moving average (recent data has more weight)"""
        if len(self.historical_sales) < periods:
            return np.mean(self.historical_sales)
        
        recent = self.historical_sales[-periods:]
        weights = np.arange(1, periods + 1)
        return np.average(recent, weights=weights)
    
    def exponential_smoothing(self, alpha=0.3):
        """Exponential smoothing forecast"""
        if not self.historical_sales:
            return 0
        
        forecast = self.historical_sales[0]
        for value in self.historical_sales[1:]:
            forecast = alpha * value + (1 - alpha) * forecast
        
        return forecast
    
    def linear_trend(self):
        """Linear trend forecast"""
        if len(self.historical_sales) < 2:
            return np.mean(self.historical_sales) if self.historical_sales else 0
        
        n = len(self.historical_sales)
        x = np.arange(n)
        y = np.array(self.historical_sales)
        
        # Linear regression
        coeffs = np.polyfit(x, y, 1)
        forecast = coeffs[0] * n + coeffs[1]
        
        return max(0, forecast)
    
    def seasonal_decompose(self, period=12):
        """Seasonal decomposition for monthly data"""
        if len(self.historical_sales) < period * 2:
            return self.linear_trend()
        
        data = np.array(self.historical_sales)
        
        # Simple seasonal decomposition
        seasonal = []
        for i in range(period):
            seasonal.append(np.mean(data[i::period]))
        
        seasonal_avg = np.mean(seasonal)
        seasonal_factors = [s / seasonal_avg for s in seasonal]
        
        # Trend
        trend = self.linear_trend()
        
        # Apply seasonality to trend
        current_period = len(self.historical_sales) % period
        forecast = trend * seasonal_factors[current_period]
        
        return max(0, forecast)
    
    def ensemble_forecast(self):
        """Ensemble of multiple methods"""
        forecasts = [
            self.moving_average(),
            self.weighted_moving_average(),
            self.exponential_smoothing(),
            self.linear_trend()
        ]
        
        # Remove outliers and average
        forecasts = [f for f in forecasts if f > 0]
        if not forecasts:
            return 0
        
        return np.mean(forecasts)


def prepare_demand_data(df, business_type='general'):
    """
    Process sales data and prepare for optimization
    
    Args:
        df: DataFrame with sales transactions or aggregated demand
        business_type: Type of business
    
    Returns:
        DataFrame with calculated demand and seasonality
    """
    parser = SalesTransactionParser(df)
    format_type = parser.detect_format(df)
    
    if format_type == 'transactional':
        # Calculate demand from transactions
        demand_summary = parser.calculate_annual_demand()
        
        # Add seasonality analysis
        seasonality_analyzer = SeasonalityAnalyzer(parser.parse_transactions())
        seasonal_factors = seasonality_analyzer.calculate_monthly_seasonality()
        festival_impact = seasonality_analyzer.detect_festival_impact()
        
        # Add seasonality info to demand summary
        demand_summary['has_seasonality'] = True
        demand_summary['seasonal_factors'] = demand_summary['item_name'].map(
            lambda x: seasonal_factors.get(x, {})
        )
        
        # Merge with original data for unit costs
        if 'unit_cost' in df.columns:
            cost_data = df.groupby('item_name')['unit_cost'].first().reset_index()
            demand_summary = demand_summary.merge(cost_data, on='item_name', how='left')
        
        # Rename for optimization
        demand_summary.rename(columns={'annual_demand': 'demand'}, inplace=True)
        
        return demand_summary
    
    else:
        # Already aggregated - just return as is
        df['has_seasonality'] = False
        if 'demand_std' not in df.columns:
            df['demand_std'] = df.get('demand', 0) * 0.2
        return df


def generate_sample_transaction_data():
    """Generate sample transaction data for testing"""
    np.random.seed(42)
    
    items = [
        'Paracetamol 500mg',
        'Amoxicillin 250mg',
        'Vitamin C Tablets',
        'Cough Syrup',
        'Antiseptic Liquid'
    ]
    
    # Generate 12 months of data
    data = []
    start_date = datetime(2025, 1, 1)
    
    for item in items:
        base_demand = np.random.randint(100, 500)
        unit_cost = np.random.uniform(2, 15)
        
        for month in range(12):
            # Add seasonality (higher in festival months)
            seasonal_factor = 1.0
            if month in [9, 10, 11]:  # Oct, Nov, Dec - festival season
                seasonal_factor = 1.5
            elif month in [2, 3]:  # Mar, Apr - moderate
                seasonal_factor = 1.2
            
            # Generate daily transactions for the month
            days_in_month = 30
            for day in range(1, days_in_month + 1):
                date = start_date + timedelta(days=month * 30 + day)
                
                # Random daily sales with seasonality
                daily_sales = int(base_demand / 30 * seasonal_factor * np.random.uniform(0.7, 1.3))
                
                if daily_sales > 0:
                    data.append({
                        'item_name': item,
                        'date': date.strftime('%Y-%m-%d'),
                        'quantity': daily_sales,
                        'unit_cost': unit_cost
                    })
    
    return pd.DataFrame(data)
