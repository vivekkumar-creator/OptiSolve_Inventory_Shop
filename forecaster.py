"""
Demand Forecasting Engine - ML-Based Time Series Analysis
Uses advanced statistical and ML models to predict future inventory demand from historical sales
Methods: Moving Average, Exponential Smoothing, ARIMA, Seasonality Detection, Trend Analysis
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.linear_model import LinearRegression


class DemandForecaster:
    """Advanced ML-based forecaster for inventory demand using time series analysis"""
    
    def __init__(self, sales_history_df):
        """
        Initialize forecaster with sales history
        
        Args:
            sales_history_df: DataFrame with columns [date, item_name, quantity_sold]
        """
        self.sales_history = sales_history_df
        self.forecasts = {}
        self.seasonality_cache = {}
        # Pre-compute global observation window so sparse items (with only
        # 1-2 sale events) are normalized over the full period, not just
        # their own sale dates (which would inflate daily rate by 365×).
        if not sales_history_df.empty:
            all_dates = pd.to_datetime(sales_history_df['date'])
            self.global_start = all_dates.min()
            self.global_end = all_dates.max()
        else:
            self.global_start = None
            self.global_end = None
        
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
        
        # Fill missing dates with zero sales.
        # Use the global observation window (not just this item's sale dates)
        # so items with only 1-2 transactions are spread over the full period
        # rather than a 1-day window that would make their daily rate = qty/1.
        if self.global_start is not None and self.global_end is not None:
            range_start = self.global_start
            range_end = self.global_end
        else:
            range_start = daily_sales['date'].min()
            range_end = daily_sales['date'].max()
        date_range = pd.date_range(start=range_start, end=range_end, freq='D')
        
        daily_sales = daily_sales.set_index('date').reindex(date_range, fill_value=0)
        daily_sales = daily_sales.reset_index()
        daily_sales.columns = ['date', 'quantity']
        
        return daily_sales
    
    def simple_moving_average(self, data, window=30):
        """Simple Moving Average (SMA) - treats all points equally"""
        if len(data) < window:
            return data['quantity'].mean()
        return data['quantity'].rolling(window=window, min_periods=1).mean().iloc[-1]
    
    def weighted_moving_average(self, data, window=30):
        """Weighted Moving Average (WMA) - gives more weight to recent data"""
        if len(data) < window:
            window = len(data)
        weights = np.arange(1, window + 1)
        recent_data = data['quantity'].tail(window).values
        wma = np.sum(weights * recent_data) / np.sum(weights)
        return wma
    
    def exponential_moving_average(self, data, span=30):
        """Exponential Moving Average (EMA) - emphasizes recent observations"""
        ema = data['quantity'].ewm(span=span, adjust=False).mean()
        return ema.iloc[-1]
    
    def exponential_smoothing(self, data, alpha=0.3):
        """Exponential smoothing with level adjustment"""
        result = [data['quantity'].iloc[0]]
        for i in range(1, len(data)):
            forecast = alpha * data['quantity'].iloc[i-1] + (1 - alpha) * result[-1]
            result.append(forecast)
        return pd.Series(result, index=data.index)
    
    def detect_seasonality(self, data):
        """
        Detect seasonal patterns using multiple methods
        Returns: seasonality_factor, pattern_type, seasonal_indices
        """
        data_copy = data.copy()
        
        # Weekly seasonality analysis
        if len(data) >= 28:  # At least 4 weeks
            data_copy['day_of_week'] = data_copy['date'].dt.dayofweek
            weekly_pattern = data_copy.groupby('day_of_week')['quantity'].mean()
            weekly_cv = weekly_pattern.std() / weekly_pattern.mean()  # Coefficient of Variation
            
            if weekly_cv > 0.15:  # Significant weekly pattern
                seasonal_factor = weekly_pattern / weekly_pattern.mean()
                return {
                    'has_seasonality': True,
                    'type': 'weekly',
                    'strength': round(weekly_cv, 3),
                    'factor': round(1 + weekly_cv * 0.5, 3),  # 50% of CV applied
                    'pattern': weekly_pattern.to_dict(),
                    'seasonal_indices': seasonal_factor.to_dict()
                }
        
        # Monthly seasonality analysis
        if len(data) >= 90:  # At least 3 months
            data_copy['month'] = data_copy['date'].dt.month
            monthly_pattern = data_copy.groupby('month')['quantity'].mean()
            monthly_cv = monthly_pattern.std() / monthly_pattern.mean()
            
            if monthly_cv > 0.20:  # Significant monthly pattern
                seasonal_factor = monthly_pattern / monthly_pattern.mean()
                return {
                    'has_seasonality': True,
                    'type': 'monthly',
                    'strength': round(monthly_cv, 3),
                    'factor': round(1 + monthly_cv * 0.5, 3),
                    'pattern': monthly_pattern.to_dict(),
                    'seasonal_indices': seasonal_factor.to_dict()
                }
        
        # No significant seasonality
        return {
            'has_seasonality': False,
            'strength': 0,
            'factor': 1.0,
            'type': 'none'
        }
    
    def calculate_trend(self, data):
        """
        Calculate trend using linear regression
        Returns: trend_direction, trend_strength, slope
        """
        if len(data) < 2:
            return {
                'direction': 'flat',
                'strength': 0,
                'slope': 0,
                'percentage_growth': 0
            }
        
        X = np.arange(len(data)).reshape(-1, 1)
        y = data['quantity'].values
        
        model = LinearRegression()
        model.fit(X, y)
        slope = model.coef_[0]
        
        # Trend strength based on slope relative to average
        avg_value = np.mean(y)
        trend_strength = abs(slope) / max(avg_value, 1) if avg_value > 0 else 0
        
        if slope > avg_value * 0.01:
            direction = 'increasing'
        elif slope < -avg_value * 0.01:
            direction = 'decreasing'
        else:
            direction = 'stable'
        
        return {
            'direction': direction,
            'strength': round(trend_strength, 3),
            'slope': round(slope, 3),
            'percentage_growth': round(slope / max(avg_value, 1) * 100, 2)
        }
    
    def forecast_arima_like(self, data):
        """
        ARIMA-like forecasting using exponential smoothing with trend and seasonality
        Combines: Level + Trend + Seasonality
        """
        if len(data) < 7:
            return data['quantity'].mean()
        
        # Try ARIMA if statsmodels available
        try:
            from statsmodels.tsa.arima.model import ARIMA
            try:
                model = ARIMA(data['quantity'].values, order=(1, 1, 1))
                results = model.fit()
                forecast = results.get_forecast(steps=1).predicted_mean.iloc[0]
                return max(forecast, 0)  # Ensure non-negative
            except:
                # Fallback if ARIMA fails
                pass
        except ImportError:
            pass
        
        # Fallback: Exponential Smoothing with Holt-Winters-like approach
        level = data['quantity'].iloc[-1]
        trend = (data['quantity'].iloc[-1] - data['quantity'].iloc[-7]) / 7 if len(data) >= 7 else 0
        
        forecast = level + trend
        return max(forecast, 0)
    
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
        """
        Advanced ML-based forecasting using:
        - Multiple Moving Averages (SMA, WMA, EMA)
        - Seasonality detection and adjustment
        - Trend analysis (linear regression)
        - Exponential smoothing
        """
        data = self.prepare_data(item_name)
        
        if len(data) == 0:
            return {
                'item_name': item_name,
                'annual_demand_forecast': 100,
                'daily_average': 0.27,
                'error': 'No sales data available'
            }
        
        # Sparse-data guard: if fewer than 3 distinct sale dates exist,
        # the MA methods would extrapolate from mostly-zero windows and
        # produce wildly inflated or zero forecasts. Use simple rate instead.
        non_zero_days = int((data['quantity'] > 0).sum())
        if non_zero_days < 3:
            total_sold = float(data['quantity'].sum())
            span_days = max(len(data), 1)
            daily_avg = total_sold / span_days
            annual_demand = daily_avg * periods
            # Use 30% std for sparse items (higher uncertainty)
            demand_std = max(annual_demand * 0.3, 1.0)
            return {
                'item_name': item_name,
                'annual_demand_forecast': round(max(annual_demand, 1.0), 2),
                'daily_average': round(daily_avg, 4),
                'demand_std': round(demand_std, 2),
                'trend': 'flat',
                'trend_strength': 0,
                'trend_percentage_growth': 0,
                'seasonality_type': 'none',
                'seasonality_strength': 0,
                'seasonality_factor': 1.0,
                'confidence_lower': round(max(annual_demand - 1.96 * demand_std, 0), 2),
                'confidence_upper': round(annual_demand + 1.96 * demand_std, 2),
                'historical_average': round(daily_avg, 4),
                'historical_std': 0,
                'forecast_accuracy': 0,
                'model': 'Simple Rate (sparse data - fewer than 3 sale events)',
                'methods_used': {'sparse': True, 'sale_events': non_zero_days}
            }

        # Calculate different moving averages
        sma_30 = self.simple_moving_average(data, window=30)
        wma_30 = self.weighted_moving_average(data, window=30)
        ema_30 = self.exponential_moving_average(data, span=30)
        
        # Ensemble: Average of three moving average methods
        ensemble_ma = (sma_30 + wma_30 + ema_30) / 3
        
        # Detect seasonality with detailed analysis
        seasonality = self.detect_seasonality(data)
        
        # Calculate trend
        trend = self.calculate_trend(data)
        
        # Base daily forecast using ensemble moving average
        daily_forecast = ensemble_ma
        
        # Apply trend adjustment
        if trend['direction'] == 'increasing':
            daily_forecast = daily_forecast * (1 + trend['strength'] * 0.5)
        elif trend['direction'] == 'decreasing':
            daily_forecast = daily_forecast * (1 - trend['strength'] * 0.3)
        
        # Apply seasonality adjustment
        seasonal_factor = seasonality.get('factor', 1.0)
        
        # Calculate annual demand with all adjustments
        annual_demand = daily_forecast * periods * seasonal_factor
        
        # Calculate confidence intervals using standard deviation
        # data is daily-aggregated; std() gives daily std dev.
        # Multiply by sqrt(365) to convert to annual-equivalent so optimizer
        # (which expects annual std and divides by sqrt(365)) works correctly.
        daily_std = data['quantity'].std()
        if pd.isna(daily_std) or daily_std == 0:
            demand_std = annual_demand * 0.2  # Default 20% annual std
        else:
            demand_std = daily_std * np.sqrt(365)  # Convert daily → annual std
        
        confidence_lower = annual_demand - (1.96 * demand_std * np.sqrt(periods/365))
        confidence_upper = annual_demand + (1.96 * demand_std * np.sqrt(periods/365))
        
        # Calculate model accuracy metrics
        mae = mean_absolute_error(
            data['quantity'].tail(30).values,
            [ensemble_ma] * min(30, len(data))
        )
        accuracy_percent = max(0, (1 - mae / max(data['quantity'].mean(), 1)) * 100)
        
        return {
            'item_name': item_name,
            'annual_demand_forecast': round(max(annual_demand, 0), 2),
            'daily_average': round(daily_forecast, 2),
            'demand_std': round(demand_std, 2),  # annual-equivalent std
            'trend': trend['direction'],
            'trend_strength': trend['strength'],
            'trend_percentage_growth': trend['percentage_growth'],
            'seasonality_type': seasonality['type'],
            'seasonality_strength': seasonality.get('strength', 0),
            'seasonality_factor': seasonality.get('factor', 1.0),
            'confidence_lower': round(max(confidence_lower, 0), 2),
            'confidence_upper': round(confidence_upper, 2),
            'historical_average': round(data['quantity'].mean(), 2),
            'historical_std': round(float(daily_std) if not pd.isna(daily_std) else 0, 2),
            'forecast_accuracy': round(accuracy_percent, 2),
            'model': 'ML Ensemble (SMA+WMA+EMA+Seasonality+Trend)',
            'methods_used': {
                'sma_30': round(sma_30, 2),
                'wma_30': round(wma_30, 2),
                'ema_30': round(ema_30, 2),
                'ensemble': round(ensemble_ma, 2)
            }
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
