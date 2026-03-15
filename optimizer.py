"""
Core Optimization Engine for Inventory Management
Uses Operations Research techniques to optimize inventory decisions
"""

import numpy as np
from scipy.optimize import minimize
from pulp import *
import math


class InventoryOptimizer:
    """Base class for inventory optimization algorithms"""
    
    def __init__(self, data):
        """
        Initialize optimizer with inventory data
        
        Args:
            data: Dict containing inventory parameters
                - demand: Average demand per period
                - holding_cost: Cost to hold one unit for one period
                - ordering_cost: Fixed cost per order
                - lead_time: Time between order and delivery
                - unit_cost: Cost per unit
                - service_level: Desired service level (0-1)
        """
        self.data = data
        self.results = {}
    
    def calculate_eoq(self):
        """
        Economic Order Quantity - optimal order quantity
        Formula: EOQ = sqrt((2 * D * K) / h)
        where D = annual demand, K = ordering cost, h = holding cost
        """
        demand = self.data.get('demand', 0)
        ordering_cost = self.data.get('ordering_cost', 0)
        holding_cost = self.data.get('holding_cost', 0)
        
        if holding_cost <= 0:
            return None
        
        eoq = math.sqrt((2 * demand * ordering_cost) / holding_cost)
        return round(eoq, 2)
    
    def calculate_reorder_point(self):
        """
        Reorder Point - when to place new order
        ROP = (Daily demand × Lead time in days) + Safety stock
        """
        annual_demand = self.data.get('demand', 0)
        daily_demand = annual_demand / 365  # Convert annual to daily
        lead_time = self.data.get('lead_time', 0)
        safety_stock = self.calculate_safety_stock()
        
        rop = (daily_demand * lead_time) + safety_stock
        return round(rop, 2)
    
    def calculate_safety_stock(self):
        """
        Safety Stock - buffer inventory for demand uncertainty
        SS = Z * σ * sqrt(L)
        where Z = service level factor, σ = demand std dev, L = lead time
        """
        service_level = self.data.get('service_level', 0.95)
        demand = self.data.get('demand', 0)
        demand_std = self.data.get('demand_std')
        
        # If no demand_std provided, calculate as 20% of demand
        if demand_std is None or demand_std == 0:
            demand_std = demand * 0.2
        
        lead_time = self.data.get('lead_time', 1)
        
        # Z-score for service levels
        z_scores = {
            0.90: 1.28,
            0.95: 1.645,
            0.99: 2.33
        }
        z = z_scores.get(service_level, 1.645)
        
        safety_stock = z * demand_std * math.sqrt(lead_time)
        
        print(f"DEBUG Safety Stock Calc: demand={demand}, demand_std={demand_std}, lead_time={lead_time}, z={z}, safety_stock={safety_stock}")
        
        return round(safety_stock, 2) if safety_stock > 0 else 0
    
    def calculate_total_cost(self, order_quantity):
        """
        Calculate total inventory cost
        TC = (D/Q)*K + (Q/2)*h + D*C
        """
        demand = self.data.get('demand', 0)
        ordering_cost = self.data.get('ordering_cost', 0)
        holding_cost = self.data.get('holding_cost', 0)
        unit_cost = self.data.get('unit_cost', 0)
        
        if order_quantity <= 0:
            return float('inf')
        
        ordering_cost_total = (demand / order_quantity) * ordering_cost
        holding_cost_total = (order_quantity / 2) * holding_cost
        purchase_cost = demand * unit_cost
        
        total_cost = ordering_cost_total + holding_cost_total + purchase_cost
        return round(total_cost, 2)
    
    def optimize(self):
        """Run complete optimization analysis"""
        eoq = self.calculate_eoq()
        rop = self.calculate_reorder_point()
        safety_stock = self.calculate_safety_stock()
        
        if eoq:
            total_cost = self.calculate_total_cost(eoq)
            annual_demand = self.data.get('demand', 0)
            orders_per_year = annual_demand / eoq
            
            # Calculate period-based order quantities
            monthly_demand = annual_demand / 12
            quarterly_demand = annual_demand / 4
            six_month_demand = annual_demand / 2
            
            # Get item name from either 'name' or 'item_name' key
            item_name = self.data.get('name') or self.data.get('item_name', 'Unknown')
            
            self.results = {
                'item_name': item_name,
                'unit_cost': self.data.get('unit_cost', 0),
                'current_stock': self.data.get('current_stock', 0),
                'eoq': eoq,
                'reorder_point': rop,
                'safety_stock': safety_stock,
                'total_annual_cost': total_cost,
                'orders_per_year': round(orders_per_year, 2),
                'days_between_orders': round(365 / orders_per_year, 2) if orders_per_year > 0 else 0,
                'average_inventory': round(eoq / 2 + safety_stock, 2),
                # Period-based ordering quantities
                'monthly_order_qty': round(monthly_demand, 2),
                'quarterly_order_qty': round(quarterly_demand, 2),
                'six_month_order_qty': round(six_month_demand, 2)
            }
        
        return self.results


class MultiItemOptimizer:
    """Optimize inventory for multiple items simultaneously"""
    
    def __init__(self, items_data, budget_constraint=None):
        """
        Args:
            items_data: List of dicts, each containing item inventory data
            budget_constraint: Optional budget limit
        """
        self.items_data = items_data
        self.budget_constraint = budget_constraint
        self.results = []
    
    def optimize_with_budget(self):
        """
        Optimize multiple items with budget constraint using Linear Programming
        """
        if not self.items_data:
            return []
        
        # Create LP problem
        prob = LpProblem("Inventory_Optimization", LpMinimize)
        
        # Decision variables: order quantities for each item
        order_quantities = {}
        for i, item in enumerate(self.items_data):
            order_quantities[i] = LpVariable(f"Q_{i}", lowBound=0, cat='Continuous')
        
        # Objective: Minimize total cost
        total_cost = 0
        for i, item in enumerate(self.items_data):
            demand = item.get('demand', 0)
            ordering_cost = item.get('ordering_cost', 0)
            holding_cost = item.get('holding_cost', 0)
            
            # Cost function for this item
            if order_quantities[i] > 0:
                total_cost += (demand * ordering_cost) / (order_quantities[i] + 1)  # +1 to avoid division by zero
                total_cost += (order_quantities[i] * holding_cost) / 2
        
        prob += total_cost
        
        # Budget constraint
        if self.budget_constraint:
            budget_usage = 0
            for i, item in enumerate(self.items_data):
                unit_cost = item.get('unit_cost', 0)
                budget_usage += order_quantities[i] * unit_cost
            prob += budget_usage <= self.budget_constraint
        
        # Solve
        prob.solve(PULP_CBC_CMD(msg=0))
        
        # Extract results
        results = []
        for i, item in enumerate(self.items_data):
            opt_quantity = value(order_quantities[i])
            
            # Calculate metrics for this item
            optimizer = InventoryOptimizer(item)
            optimizer.data['suggested_order_quantity'] = opt_quantity
            item_results = optimizer.optimize()
            item_results['item_name'] = item.get('name', f'Item_{i}')
            item_results['optimized_quantity'] = round(opt_quantity, 2) if opt_quantity else 0
            
            results.append(item_results)
        
        self.results = results
        return results
    
    def optimize_without_budget(self):
        """Optimize each item independently (no budget constraint)"""
        results = []
        
        for i, item in enumerate(self.items_data):
            optimizer = InventoryOptimizer(item)
            item_results = optimizer.optimize()
            item_results['item_name'] = item.get('name', f'Item_{i}')
            results.append(item_results)
        
        self.results = results
        return results
    
    def optimize(self):
        """Run optimization with or without budget constraint"""
        if self.budget_constraint:
            return self.optimize_with_budget()
        else:
            return self.optimize_without_budget()


class DemandForecaster:
    """Forecast future demand based on historical data"""
    
    def __init__(self, historical_demand):
        """
        Args:
            historical_demand: List of historical demand values
        """
        self.historical_demand = historical_demand
    
    def moving_average(self, periods=3):
        """Calculate moving average forecast"""
        if len(self.historical_demand) < periods:
            return np.mean(self.historical_demand)
        
        recent_data = self.historical_demand[-periods:]
        return np.mean(recent_data)
    
    def exponential_smoothing(self, alpha=0.3):
        """Exponential smoothing forecast"""
        if not self.historical_demand:
            return 0
        
        forecast = self.historical_demand[0]
        for demand in self.historical_demand[1:]:
            forecast = alpha * demand + (1 - alpha) * forecast
        
        return forecast
    
    def trend_forecast(self):
        """Linear trend forecast"""
        if len(self.historical_demand) < 2:
            return np.mean(self.historical_demand) if self.historical_demand else 0
        
        n = len(self.historical_demand)
        x = np.arange(n)
        y = np.array(self.historical_demand)
        
        # Linear regression
        coeffs = np.polyfit(x, y, 1)
        forecast = coeffs[0] * n + coeffs[1]  # Next period
        
        return max(0, forecast)  # Demand can't be negative
    
    def get_forecast(self, method='moving_average'):
        """Get demand forecast using specified method"""
        methods = {
            'moving_average': self.moving_average,
            'exponential_smoothing': self.exponential_smoothing,
            'trend': self.trend_forecast
        }
        
        forecast_func = methods.get(method, self.moving_average)
        return round(forecast_func(), 2)


def calculate_abc_analysis(items_data):
    """
    ABC Analysis - Categorize items by importance
    A items: Top 20% of items contributing to 80% of value
    B items: Next 30% contributing to 15% of value
    C items: Remaining 50% contributing to 5% of value
    """
    # Calculate value for each item
    items_with_value = []
    for item in items_data:
        annual_value = item.get('demand', 0) * item.get('unit_cost', 0)
        items_with_value.append({
            'name': item.get('name', 'Unknown'),
            'annual_value': annual_value,
            'data': item
        })
    
    # Sort by value
    items_with_value.sort(key=lambda x: x['annual_value'], reverse=True)
    
    # Calculate cumulative percentage
    total_value = sum(item['annual_value'] for item in items_with_value)
    cumulative_percentage = 0
    
    results = []
    for item in items_with_value:
        percentage = (item['annual_value'] / total_value * 100) if total_value > 0 else 0
        cumulative_percentage += percentage
        
        # Categorize
        if cumulative_percentage <= 80:
            category = 'A'
        elif cumulative_percentage <= 95:
            category = 'B'
        else:
            category = 'C'
        
        results.append({
            'name': item['name'],
            'annual_value': round(item['annual_value'], 2),
            'percentage': round(percentage, 2),
            'cumulative_percentage': round(cumulative_percentage, 2),
            'category': category
        })
    
    return results
