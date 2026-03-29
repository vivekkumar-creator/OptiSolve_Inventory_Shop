"""
Medical/Pharmacy Inventory Optimization
Implements VEN, FSN, and specialized models for medical inventory
"""

import math
import numpy as np


class MedicalInventoryOptimizer:
    """Specialized optimizer for medical/pharmacy inventory"""
    
    # Critical medical items that should never stock out
    VITAL_ITEMS = [
        'Paracetamol', 'Ibuprofen', 'Amoxicillin', 'Azithromycin',
        'Insulin', 'Aspirin', 'Oxygen', 'Adrenaline', 'Atropine'
    ]
    
    ESSENTIAL_ITEMS = [
        'Cetirizine', 'Omeprazole', 'Metformin', 'Vitamin', 'Iron'
    ]
    
    @staticmethod
    def classify_ven(item_name):
        """
        VEN Classification for medical items
        V = Vital (life-saving, must always be available)
        E = Essential (important, required for treatment)
        N = Non-essential (desirable but not critical)
        """
        item_lower = item_name.lower()
        
        for vital in MedicalInventoryOptimizer.VITAL_ITEMS:
            if vital.lower() in item_lower:
                return 'V'
        
        for essential in MedicalInventoryOptimizer.ESSENTIAL_ITEMS:
            if essential.lower() in item_lower:
                return 'E'
        
        return 'N'
    
    @staticmethod
    def classify_fsn(annual_demand, avg_demand_all_items):
        """
        FSN Classification based on demand velocity
        F = Fast-moving (high turnover)
        S = Slow-moving (moderate turnover)
        N = Non-moving (low or no turnover)
        """
        if annual_demand >= avg_demand_all_items * 1.5:
            return 'F'
        elif annual_demand >= avg_demand_all_items * 0.5:
            return 'S'
        else:
            return 'N'
    
    @staticmethod
    def get_service_level_by_ven(ven_class):
        """Return recommended service level based on VEN classification"""
        levels = {
            'V': 0.99,  # 99% for vital items
            'E': 0.95,  # 95% for essential
            'N': 0.90   # 90% for non-essential
        }
        return levels.get(ven_class, 0.95)
    
    @staticmethod
    def calculate_order_quantity(annual_demand, strategy='eoq', ordering_cost=100, holding_cost_rate=0.2, unit_cost=10):
        """
        Calculate order quantity based on strategy
        
        Args:
            annual_demand: Forecasted annual demand
            strategy: 'eoq', 'periodic_monthly', 'periodic_quarterly', 'periodic_biannual', 'min_max', 'ven_critical'
            ordering_cost: Fixed cost per order
            holding_cost_rate: Holding cost as % of unit cost (e.g., 0.2 = 20%)
            unit_cost: Unit cost of item
        """
        holding_cost_per_unit = unit_cost * holding_cost_rate
        
        if strategy == 'eoq':
            # Standard EOQ formula
            if holding_cost_per_unit > 0:
                eoq = math.sqrt((2 * annual_demand * ordering_cost) / holding_cost_per_unit)
                return round(eoq, 2)
            return annual_demand / 12  # Fallback to monthly
        
        elif strategy == 'periodic_monthly':
            # Order enough for 1 month + safety buffer
            return round(annual_demand / 12, 2)
        
        elif strategy == 'periodic_quarterly':
            # Order enough for 3 months + safety buffer
            return round(annual_demand / 4, 2)
        
        elif strategy == 'periodic_biannual':
            # Order enough for 6 months + safety buffer
            return round(annual_demand / 2, 2)
        
        elif strategy == 'min_max':
            # Order up to Max level when stock hits Min
            # Max = (Lead time + Review period) demand + Safety stock
            # Order quantity varies based on current stock
            review_period_days = 30  # Monthly review
            lead_time_days = 7
            total_days = review_period_days + lead_time_days
            max_stock = (annual_demand / 365) * total_days
            return round(max_stock, 2)
        
        elif strategy == 'ven_critical':
            # For critical items, order more frequently with higher safety stock
            # Order for 2 months worth
            return round(annual_demand / 6, 2)
        
        else:
            return round(annual_demand / 12, 2)  # Default to monthly
    
    @staticmethod
    def optimize_with_strategy(item_data, strategy='eoq'):
        """
        Optimize single item with chosen strategy
        
        Returns dict with:
        - order_quantity
        - reorder_point
        - safety_stock
        - ven_class
        - fsn_class
        - recommended_action
        """
        annual_demand = item_data.get('demand', item_data.get('annual_demand', 0))
        unit_cost = item_data.get('unit_cost', item_data.get('supply_price', 0))
        item_name = (
            item_data.get('item_name')
            or item_data.get('name')
            or item_data.get('generic_name')
            or item_data.get('item_id')
            or ''
        )
        lead_time = item_data.get('lead_time', item_data.get('lead_time_days', 5))
        # demand_std from callers is annual std; convert to daily for safety stock formula
        annual_demand_std = item_data.get('demand_std', annual_demand * 0.2)
        demand_std = annual_demand_std / math.sqrt(365)  # Daily std
        ordering_cost = item_data.get('ordering_cost', 100)
        holding_cost_rate = item_data.get('holding_cost', 0.2)  # This is the rate (e.g., 0.2 = 20%)
        holding_cost_per_unit = unit_cost * holding_cost_rate  # Annual holding cost per unit
        
        # Classify item
        ven_class = MedicalInventoryOptimizer.classify_ven(item_name)
        
        # Adjust service level based on VEN
        if strategy == 'ven_critical' or ven_class == 'V':
            service_level = 0.99
        elif ven_class == 'E':
            service_level = 0.95
        else:
            service_level = item_data.get('service_level', 0.95)
        
        # Calculate order quantity
        order_qty = MedicalInventoryOptimizer.calculate_order_quantity(
            annual_demand, strategy, ordering_cost, holding_cost_rate, unit_cost
        )
        
        # Calculate safety stock
        z_scores = {0.90: 1.28, 0.95: 1.645, 0.99: 2.33}
        z = z_scores.get(service_level, 1.645)
        safety_stock = z * demand_std * math.sqrt(lead_time)
        # Safety stock is a physical unit count — always round up to nearest whole unit,
        # with a minimum of 1 (can't hold fractional inventory).
        safety_stock = max(math.ceil(safety_stock), 1)
        
        # Calculate reorder point
        daily_demand = annual_demand / 365
        reorder_point = (daily_demand * lead_time) + safety_stock
        
        # Calculate costs
        if order_qty > 0:
            ordering_cost_total = (annual_demand / order_qty) * ordering_cost
            holding_cost_total = (order_qty / 2) * holding_cost_per_unit
            purchase_cost = annual_demand * unit_cost
            optimization_cost = ordering_cost_total + holding_cost_total  # Just ordering + holding
            total_cost = optimization_cost + purchase_cost  # Total including purchase
        else:
            ordering_cost_total = 0
            holding_cost_total = 0
            purchase_cost = annual_demand * unit_cost
            optimization_cost = 0
            total_cost = purchase_cost
        
        # Generate recommendation
        recommendation = MedicalInventoryOptimizer._generate_recommendation(
            ven_class, annual_demand, strategy
        )
        
        return {
            'item_name': item_name,
            'unit_cost': round(unit_cost, 2),
            'order_quantity': round(order_qty, 2),
            'reorder_point': round(reorder_point, 2),
            'safety_stock': int(safety_stock),
            'ven_class': ven_class,
            'service_level': service_level,
            'ordering_cost': round(ordering_cost_total, 2),
            'holding_cost': round(holding_cost_total, 2),
            'optimization_cost': round(optimization_cost, 2),  # Ordering + Holding only
            'purchase_cost': round(purchase_cost, 2),
            'total_annual_cost': round(total_cost, 2),
            'orders_per_year': round(annual_demand / order_qty, 2) if order_qty > 0 else 0,
            'recommendation': recommendation,
            'strategy_used': strategy
        }
    
    @staticmethod
    def _generate_recommendation(ven_class, annual_demand, strategy):
        """Generate actionable recommendation based on classification"""
        if ven_class == 'V':
            return f"CRITICAL: Maintain 99% service level. Never allow stockout. Using {strategy} strategy."
        elif ven_class == 'E':
            return f"ESSENTIAL: Maintain 95% service level. Monitor closely. Using {strategy} strategy."
        else:
            return f"NON-ESSENTIAL: 90% service level acceptable. Using {strategy} strategy."
