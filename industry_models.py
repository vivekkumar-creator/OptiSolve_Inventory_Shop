"""
Industry-Specific Optimization Models
Customized for Textile, Medical, Restaurant, and Retail businesses
"""

import sys
import os
# Add backend directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from optimizer import InventoryOptimizer, MultiItemOptimizer
import numpy as np


class TextileShopOptimizer(InventoryOptimizer):
    """
    Optimized for textile/clothing shops
    Special considerations:
    - Seasonal demand variations
    - Fashion trends (obsolescence risk)
    - Size/color variations
    """
    
    def __init__(self, data):
        super().__init__(data)
        self.industry = 'textile'
    
    def apply_seasonality_factor(self):
        """Adjust demand based on season"""
        season = self.data.get('season', 'regular')
        
        seasonality_factors = {
            'peak': 1.5,      # Festival/wedding season
            'regular': 1.0,
            'off': 0.6        # Off-season
        }
        
        factor = seasonality_factors.get(season, 1.0)
        adjusted_demand = self.data.get('demand', 0) * factor
        
        return adjusted_demand
    
    def calculate_obsolescence_cost(self):
        """Calculate cost of fashion obsolescence"""
        fashion_life = self.data.get('fashion_life_months', 12)
        unit_cost = self.data.get('unit_cost', 0)
        
        # Higher obsolescence for shorter fashion life
        obsolescence_rate = 0.5 / fashion_life  # 50% loss over fashion life
        obsolescence_cost = unit_cost * obsolescence_rate
        
        return obsolescence_cost
    
    def optimize(self):
        """Textile-specific optimization"""
        # Adjust for seasonality
        original_demand = self.data.get('demand', 0)
        self.data['demand'] = self.apply_seasonality_factor()
        
        # Add obsolescence to holding cost
        obsolescence_cost = self.calculate_obsolescence_cost()
        self.data['holding_cost'] = self.data.get('holding_cost', 0) + obsolescence_cost
        
        # Run standard optimization
        results = super().optimize()
        
        # Add textile-specific insights
        results['seasonality_adjusted_demand'] = self.data['demand']
        results['original_demand'] = original_demand
        results['obsolescence_cost'] = round(obsolescence_cost, 2)
        results['industry'] = self.industry
        
        return results


class MedicalStoreOptimizer(InventoryOptimizer):
    """
    Optimized for medical/pharmacy stores
    Special considerations:
    - Expiry dates
    - High service level requirements
    - Regulatory compliance
    - Temperature-sensitive items
    """
    
    def __init__(self, data):
        super().__init__(data)
        self.industry = 'medical'
        # Medical stores need high service levels
        self.data['service_level'] = max(self.data.get('service_level', 0.99), 0.99)
    
    def calculate_expiry_adjusted_eoq(self):
        """Adjust EOQ for expiry considerations"""
        eoq = self.calculate_eoq()
        shelf_life_days = self.data.get('shelf_life_days', 365)
        demand = self.data.get('demand', 0)
        
        # Don't order more than 60% of shelf life consumption
        max_safe_quantity = (demand / 365) * shelf_life_days * 0.6
        
        adjusted_eoq = min(eoq, max_safe_quantity) if eoq else max_safe_quantity
        
        return round(adjusted_eoq, 2)
    
    def calculate_wastage_cost(self):
        """Calculate expected wastage due to expiry"""
        shelf_life_days = self.data.get('shelf_life_days', 365)
        demand = self.data.get('demand', 0)
        unit_cost = self.data.get('unit_cost', 0)
        
        # Estimate wastage rate based on shelf life
        if shelf_life_days < 30:
            wastage_rate = 0.10  # 10% wastage for short shelf life
        elif shelf_life_days < 90:
            wastage_rate = 0.05
        elif shelf_life_days < 180:
            wastage_rate = 0.02
        else:
            wastage_rate = 0.01
        
        wastage_cost = demand * unit_cost * wastage_rate
        
        return round(wastage_cost, 2)
    
    def optimize(self):
        """Medical store-specific optimization"""
        # Calculate expiry-adjusted EOQ
        expiry_adjusted_eoq = self.calculate_expiry_adjusted_eoq()
        
        # Run standard optimization
        results = super().optimize()
        
        # Override EOQ with expiry-adjusted value
        results['eoq'] = expiry_adjusted_eoq
        results['expiry_adjusted'] = True
        
        # Calculate wastage
        wastage_cost = self.calculate_wastage_cost()
        results['annual_wastage_cost'] = wastage_cost
        results['total_annual_cost'] = results.get('total_annual_cost', 0) + wastage_cost
        
        # Add medical-specific insights
        shelf_life = self.data.get('shelf_life_days', 365)
        results['shelf_life_days'] = shelf_life
        results['critical_item'] = shelf_life < 90 or self.data.get('service_level', 0) >= 0.99
        results['industry'] = self.industry
        
        return results


class RestaurantInventoryOptimizer(InventoryOptimizer):
    """
    Optimized for restaurants/food service
    Special considerations:
    - Perishability
    - Daily/weekly demand patterns
    - Storage constraints
    - Freshness requirements
    """
    
    def __init__(self, data):
        super().__init__(data)
        self.industry = 'restaurant'
    
    def calculate_freshness_adjusted_order(self):
        """Calculate order quantity considering freshness"""
        daily_demand = self.data.get('demand', 0) / 365
        freshness_days = self.data.get('freshness_days', 7)
        
        # Order for freshness period + small buffer
        order_quantity = daily_demand * (freshness_days * 0.8)
        
        return round(order_quantity, 2)
    
    def calculate_spoilage_cost(self):
        """Calculate expected spoilage cost"""
        freshness_days = self.data.get('freshness_days', 7)
        demand = self.data.get('demand', 0)
        unit_cost = self.data.get('unit_cost', 0)
        
        # Spoilage rate based on freshness window
        if freshness_days <= 1:
            spoilage_rate = 0.15  # 15% for same-day items
        elif freshness_days <= 3:
            spoilage_rate = 0.10
        elif freshness_days <= 7:
            spoilage_rate = 0.05
        else:
            spoilage_rate = 0.02
        
        annual_spoilage = demand * unit_cost * spoilage_rate
        
        return round(annual_spoilage, 2)
    
    def calculate_order_frequency(self):
        """Recommend order frequency based on freshness"""
        freshness_days = self.data.get('freshness_days', 7)
        
        if freshness_days <= 1:
            return "Daily", 365
        elif freshness_days <= 3:
            return "Every 2 days", 182
        elif freshness_days <= 7:
            return "Weekly", 52
        else:
            return "Bi-weekly", 26
    
    def optimize(self):
        """Restaurant-specific optimization"""
        # Calculate freshness-based order quantity
        freshness_order = self.calculate_freshness_adjusted_order()
        
        # Get standard optimization
        results = super().optimize()
        
        # Use smaller of EOQ or freshness-based quantity
        results['eoq'] = min(results.get('eoq', freshness_order), freshness_order)
        results['freshness_adjusted_quantity'] = freshness_order
        
        # Calculate spoilage
        spoilage_cost = self.calculate_spoilage_cost()
        results['annual_spoilage_cost'] = spoilage_cost
        results['total_annual_cost'] = results.get('total_annual_cost', 0) + spoilage_cost
        
        # Recommend order frequency
        frequency_text, orders_per_year = self.calculate_order_frequency()
        results['recommended_frequency'] = frequency_text
        results['orders_per_year'] = orders_per_year
        
        results['freshness_days'] = self.data.get('freshness_days', 7)
        results['industry'] = self.industry
        
        return results


class RetailStoreOptimizer(InventoryOptimizer):
    """
    Optimized for general retail stores
    Special considerations:
    - Product variety
    - Shelf space constraints
    - Promotional impacts
    - ABC analysis
    """
    
    def __init__(self, data):
        super().__init__(data)
        self.industry = 'retail'
    
    def apply_promotional_adjustment(self):
        """Adjust demand for promotional periods"""
        promotion_factor = self.data.get('promotion_factor', 1.0)
        base_demand = self.data.get('demand', 0)
        
        # Promotional factor > 1 means promotion expected
        adjusted_demand = base_demand * promotion_factor
        
        return adjusted_demand
    
    def calculate_shelf_space_constraint(self):
        """Consider shelf space limitations"""
        max_shelf_capacity = self.data.get('max_shelf_capacity', float('inf'))
        eoq = self.calculate_eoq()
        
        if eoq and max_shelf_capacity < float('inf'):
            return min(eoq, max_shelf_capacity)
        
        return eoq
    
    def optimize(self):
        """Retail-specific optimization"""
        # Apply promotional adjustments
        if self.data.get('promotion_factor'):
            self.data['demand'] = self.apply_promotional_adjustment()
        
        # Run standard optimization
        results = super().optimize()
        
        # Apply shelf space constraint
        constrained_eoq = self.calculate_shelf_space_constraint()
        if constrained_eoq:
            results['eoq'] = constrained_eoq
            results['shelf_space_constrained'] = constrained_eoq < results.get('eoq', constrained_eoq)
        
        results['industry'] = self.industry
        
        return results


class IndustryOptimizerFactory:
    """Factory to create industry-specific optimizers"""
    
    @staticmethod
    def create_optimizer(industry_type, data):
        """
        Create appropriate optimizer based on industry
        
        Args:
            industry_type: 'textile', 'medical', 'restaurant', 'retail', 'general'
            data: Inventory data dictionary
        
        Returns:
            Appropriate optimizer instance
        """
        optimizers = {
            'textile': TextileShopOptimizer,
            'medical': MedicalStoreOptimizer,
            'restaurant': RestaurantInventoryOptimizer,
            'retail': RetailStoreOptimizer,
            'general': InventoryOptimizer
        }
        
        optimizer_class = optimizers.get(industry_type, InventoryOptimizer)
        return optimizer_class(data)
    
    @staticmethod
    def batch_optimize(industry_type, items_data, budget=None):
        """
        Optimize multiple items for specific industry
        
        Args:
            industry_type: Industry type
            items_data: List of item dictionaries
            budget: Optional budget constraint
        
        Returns:
            List of optimization results
        """
        results = []
        
        for item_data in items_data:
            optimizer = IndustryOptimizerFactory.create_optimizer(industry_type, item_data)
            result = optimizer.optimize()
            results.append(result)
        
        return results


def get_industry_template(industry_type):
    """
    Get template parameters for industry
    
    Returns:
        Dictionary with recommended parameters and constraints
    """
    templates = {
        'textile': {
            'name': 'Textile/Clothing Shop',
            'typical_ordering_cost': 500,
            'typical_holding_cost_rate': 0.15,
            'typical_lead_time': 7,
            'service_level': 0.95,
            'key_considerations': [
                'Seasonal demand variations',
                'Fashion obsolescence',
                'Size/color variety management',
                'Return and exchange handling'
            ],
            'special_fields': ['season', 'fashion_life_months'],
            'recommendations': [
                'Order smaller quantities for fashion items',
                'Stock more basics items',
                'Plan for peak seasons (weddings, festivals)'
            ]
        },
        'medical': {
            'name': 'Medical Store/Pharmacy',
            'typical_ordering_cost': 300,
            'typical_holding_cost_rate': 0.20,
            'typical_lead_time': 3,
            'service_level': 0.99,
            'key_considerations': [
                'Expiry date management',
                'High service level requirements',
                'Temperature-sensitive storage',
                'Regulatory compliance'
            ],
            'special_fields': ['shelf_life_days', 'temperature_sensitive'],
            'recommendations': [
                'Never stockout on critical medicines',
                'Implement FEFO (First Expire First Out)',
                'Monitor expiry dates closely',
                'Higher safety stock for emergency medicines'
            ]
        },
        'restaurant': {
            'name': 'Restaurant/Food Service',
            'typical_ordering_cost': 200,
            'typical_holding_cost_rate': 0.25,
            'typical_lead_time': 2,
            'service_level': 0.95,
            'key_considerations': [
                'Perishability and freshness',
                'Daily demand patterns',
                'Menu planning impact',
                'Storage space constraints'
            ],
            'special_fields': ['freshness_days', 'storage_type'],
            'recommendations': [
                'Order frequently for fresh items',
                'Daily ordering for perishables',
                'Weekly for dry goods',
                'Build supplier relationships for quick delivery'
            ]
        },
        'retail': {
            'name': 'Retail Store',
            'typical_ordering_cost': 400,
            'typical_holding_cost_rate': 0.18,
            'typical_lead_time': 5,
            'service_level': 0.95,
            'key_considerations': [
                'Product variety management',
                'Shelf space optimization',
                'Promotional planning',
                'ABC classification'
            ],
            'special_fields': ['promotion_factor', 'max_shelf_capacity'],
            'recommendations': [
                'Use ABC analysis for focus',
                'Stock A items heavily',
                'Consider shelf space for B/C items',
                'Plan ahead for promotions'
            ]
        },
        'general': {
            'name': 'General Business',
            'typical_ordering_cost': 350,
            'typical_holding_cost_rate': 0.20,
            'typical_lead_time': 5,
            'service_level': 0.95,
            'key_considerations': [
                'Basic inventory management',
                'Cost optimization',
                'Service level balance'
            ],
            'special_fields': [],
            'recommendations': [
                'Focus on high-value items',
                'Maintain adequate safety stock',
                'Review inventory regularly'
            ]
        }
    }
    
    return templates.get(industry_type, templates['general'])
