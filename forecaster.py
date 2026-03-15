"""
Demand Forecasting Engine
Uses time series models to predict future inventory demand from historical sales
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.metrics import mean_absolute_error, mean_squared_error


class DemandForecaster:
    """Forecast future demand using historical sales data"""
    
    def __init__(self, sales_history_df):
        """
        Initialize forecaster with sales history
        
        Args:
            sales_history_df: DataFrame with columns [date, item_name, quantity_sold]
        """
        self.sales_history = sales_history_df
        self.forecasts = {}
        
    def prepare_data(self, item_name):
        """Prepare time series data for a specific item"""
        item_sales = self.sales_history[
            self.sales_history['item_name'] == item_name
        ].copy()
        
        # Ensure date column is datetime
        item_sales['date'] = pd.to_datetime(item_sales['date'])
        item_sales = item_sales.sort_values('date')
        
        # Aggregate by day (in case multiple transactions per day)
        daily_sales = item_sales.groupby('date')['quantity_sold'].sum().reset_index()
        
        # Fill missing dates with zero sales
        date_range = pd.date_range(
            start=daily_sales['date'].min(),
            end=daily_sales['date'].max(),
            freq='D'
        )
        
        daily_sales = daily_sales.set_index('date').reindex(date_range, fill_value=0)
        daily_sales = daily_sales.reset_index()
        daily_sales.columns = ['date', 'quantity']
        
        return daily_sales
    
    def simple_moving_average(self, data, window=30):
        """Simple moving average forecast"""
        return data['quantity'].rolling(window=window, min_periods=1).mean()
    
    def exponential_smoothing(self, data, alpha=0.3):
        """Exponential smoothing forecast"""
        result = [data['quantity'].iloc[0]]
        
        for i in range(1, len(data)):
            forecast = alpha * data['quantity'].iloc[i-1] + (1 - alpha) * result[-1]
            result.append(forecast)
        
        return pd.Series(result, index=data.index)
    
    def detect_seasonality(self, data):
        """Detect seasonal patterns in sales data"""
        # Check for weekly patterns (7-day cycle)
        data_copy = data.copy()
        data_copy['day_of_week'] = data_copy['date'].dt.dayofweek
        weekly_pattern = data_copy.groupby('day_of_week')['quantity'].mean()
        
        # Check variation
        if weekly_pattern.std() > weekly_pattern.mean() * 0.2:
            return {
                'has_seasonality': True,
                'type': 'weekly',
                'pattern': weekly_pattern.to_dict()
            }
        
        # Check for monthly patterns
        data_copy['month'] = data_copy['date'].dt.month
        monthly_pattern = data_copy.groupby('month')['quantity'].mean()
        
        if monthly_pattern.std() > monthly_pattern.mean() * 0.3:
            return {
                'has_seasonality': True,
                'type': 'monthly',
                'pattern': monthly_pattern.to_dict()
            }
        
        return {'has_seasonality': False}
    
    def forecast_prophet(self, item_name, periods=365):
        """
        Forecast using Facebook Prophet
        Requires: pip install prophet
        """
        try:
            from prophet import Prophet
            
            data = self.prepare_data(item_name)
            
            # Prophet requires specific column names
            prophet_df = pd.DataFrame({
                'ds': data['date'],
                'y': data['quantity']
            })
            
            # Initialize and fit model
            model = Prophet(
                yearly_seasonality=True,
                weekly_seasonality=True,
                daily_seasonality=False,
                changepoint_prior_scale=0.05
            )
            
            model.fit(prophet_df)
            
            # Create future dates
            future = model.make_future_dataframe(periods=periods)
            
            # Make predictions
            forecast = model.predict(future)
            
            # Calculate annual demand from forecast
            future_forecast = forecast.tail(periods)
            annual_demand = future_forecast['yhat'].sum()
            
            # Get trend info
            trend_direction = 'increasing' if forecast['trend'].iloc[-1] > forecast['trend'].iloc[0] else 'decreasing'
            
            return {
                'item_name': item_name,
                'annual_demand_forecast': round(annual_demand, 2),
                'daily_average': round(annual_demand / 365, 2),
                'trend': trend_direction,
                'confidence_lower': round(future_forecast['yhat_lower'].sum(), 2),
                'confidence_upper': round(future_forecast['yhat_upper'].sum(), 2),
                'historical_average': round(data['quantity'].mean(), 2),
                'model': 'Prophet'
            }
            
        except ImportError:
            # Fall back to simpler method if Prophet not installed
            return self.forecast_simple(item_name, periods)
    
    def forecast_simple(self, item_name, periods=365):
        """Simple exponential smoothing forecast (no external dependencies)"""
        data = self.prepare_data(item_name)
        
        # Exponential smoothing
        smoothed = self.exponential_smoothing(data, alpha=0.3)
        
        # Detect seasonality
        seasonality = self.detect_seasonality(data)
        
        # Calculate base forecast
        recent_average = data['quantity'].tail(90).mean()  # Last 3 months
        historical_average = data['quantity'].mean()
        
        # Weighted average favoring recent data
        daily_forecast = 0.7 * recent_average + 0.3 * historical_average
        
        # Apply seasonal adjustment if detected
        if seasonality['has_seasonality']:
            seasonal_factor = 1.1  # 10% increase during peak season
        else:
            seasonal_factor = 1.0
        
        annual_demand = daily_forecast * periods * seasonal_factor
        
        # Calculate trend
        first_half = data['quantity'].head(len(data)//2).mean()
        second_half = data['quantity'].tail(len(data)//2).mean()
        trend_direction = 'increasing' if second_half > first_half else 'decreasing'
        
        # Calculate demand standard deviation (for safety stock calculation)
        demand_std = data['quantity'].std()
        if pd.isna(demand_std) or demand_std == 0:
            demand_std = annual_demand * 0.2  # Default 20% of annual demand
        
        return {
            'item_name': item_name,
            'annual_demand_forecast': round(annual_demand, 2),
            'daily_average': round(daily_forecast, 2),
            'demand_std': round(demand_std, 2),
            'trend': trend_direction,
            'confidence_lower': round(annual_demand * 0.85, 2),
            'confidence_upper': round(annual_demand * 1.15, 2),
            'historical_average': round(historical_average, 2),
            'seasonality': seasonality,
            'model': 'Exponential Smoothing'
        }
    
    def forecast_all_items(self, method='simple'):
        """Forecast demand for all items in sales history"""
        unique_items = self.sales_history['item_name'].unique()
        
        forecasts = []
        for item in unique_items:
            try:
                if method == 'prophet':
                    forecast = self.forecast_prophet(item)
                else:
                    forecast = self.forecast_simple(item)
                
                forecasts.append(forecast)
            except Exception as e:
                print(f"Error forecasting {item}: {e}")
                continue
        
        return pd.DataFrame(forecasts)
    
    def calculate_forecast_accuracy(self, item_name, test_days=30):
        """Calculate forecast accuracy using holdout validation"""
        data = self.prepare_data(item_name)
        
        # Split data
        train = data.iloc[:-test_days]
        test = data.iloc[-test_days:]
        
        # Simple forecast on training data
        train_avg = train['quantity'].mean()
        predictions = [train_avg] * len(test)
        
        # Calculate metrics
        mae = mean_absolute_error(test['quantity'], predictions)
        rmse = np.sqrt(mean_squared_error(test['quantity'], predictions))
        
        return {
            'mae': round(mae, 2),
            'rmse': round(rmse, 2),
            'accuracy_percent': round((1 - mae / test['quantity'].mean()) * 100, 2)
        }
