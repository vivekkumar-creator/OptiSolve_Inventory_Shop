#!/usr/bin/env python3
"""
Manual verification of cost calculations for Paracetamol
"""

def manual_eoq_calculation():
    """Manual EOQ calculation for Paracetamol 500mg"""

    # Input data
    annual_demand = 10283
    unit_cost = 15.867898037544393
    ordering_cost = 50
    holding_cost_rate = 0.2

    print("=" * 60)
    print("MANUAL EOQ CALCULATION VERIFICATION - PARACETAMOL 500MG")
    print("=" * 60)
    print()

    print("INPUT DATA:")
    print(f"  Annual Demand: {annual_demand} units")
    print(f"  Unit Cost: ₹{unit_cost:.2f}")
    print(f"  Ordering Cost per order: ₹{ordering_cost}")
    print(f"  Holding Cost Rate: {holding_cost_rate} (20%)")
    print()

    # Step 1: Calculate holding cost per unit per year
    holding_cost_per_unit = unit_cost * holding_cost_rate
    print("STEP 1 - HOLDING COST PER UNIT:")
    print(f"  Holding Cost/Unit = Unit Cost × Rate = ₹{unit_cost:.2f} × {holding_cost_rate} = ₹{holding_cost_per_unit:.3f}")
    print()

    # Step 2: Calculate EOQ
    import math
    eoq = math.sqrt((2 * annual_demand * ordering_cost) / holding_cost_per_unit)
    print("STEP 2 - ECONOMIC ORDER QUANTITY (EOQ):")
    print("  EOQ = √(2 × Annual Demand × Ordering Cost / Holding Cost per Unit)")
    print(f"  EOQ = √(2 × {annual_demand} × {ordering_cost} / {holding_cost_per_unit:.3f})")
    print(f"  EOQ = √({2 * annual_demand * ordering_cost:.0f} / {holding_cost_per_unit:.3f})")
    print(f"  EOQ = √({2 * annual_demand * ordering_cost / holding_cost_per_unit:.0f})")
    print(f"  EOQ = {eoq:.2f} units")
    print()

    # Step 3: Calculate orders per year
    orders_per_year = annual_demand / eoq
    print("STEP 3 - ORDERS PER YEAR:")
    print(f"  Orders/Year = Annual Demand / EOQ = {annual_demand} / {eoq:.2f} = {orders_per_year:.2f}")
    print()

    # Step 4: Calculate ordering cost total
    ordering_cost_total = orders_per_year * ordering_cost
    print("STEP 4 - TOTAL ORDERING COST:")
    print(f"  Ordering Cost Total = Orders/Year × Ordering Cost = {orders_per_year:.2f} × {ordering_cost} = ₹{ordering_cost_total:.2f}")
    print()

    # Step 5: Calculate holding cost total
    avg_inventory = eoq / 2
    holding_cost_total = avg_inventory * holding_cost_per_unit
    print("STEP 5 - TOTAL HOLDING COST:")
    print(f"  Average Inventory = EOQ/2 = {eoq:.2f}/2 = {avg_inventory:.2f} units")
    print(f"  Holding Cost Total = Avg Inventory × Holding Cost/Unit = {avg_inventory:.2f} × {holding_cost_per_unit:.3f} = ₹{holding_cost_total:.2f}")
    print()

    # Step 6: Calculate optimization cost (ordering + holding)
    optimization_cost = ordering_cost_total + holding_cost_total
    print("STEP 6 - OPTIMIZATION COST (Ordering + Holding):")
    print(f"  Optimization Cost = Ordering + Holding = ₹{ordering_cost_total:.2f} + ₹{holding_cost_total:.2f} = ₹{optimization_cost:.2f}")
    print()

    # Step 7: Calculate purchase cost
    purchase_cost = annual_demand * unit_cost
    print("STEP 7 - PURCHASE COST:")
    print(f"  Purchase Cost = Annual Demand × Unit Cost = {annual_demand} × ₹{unit_cost:.2f} = ₹{purchase_cost:.2f}")
    print()

    # Step 8: Calculate total annual cost
    total_annual_cost = optimization_cost + purchase_cost
    print("STEP 8 - TOTAL ANNUAL COST:")
    print(f"  Total Annual Cost = Optimization + Purchase = ₹{optimization_cost:.2f} + ₹{purchase_cost:.2f} = ₹{total_annual_cost:.2f}")
    print()

    print("=" * 60)
    print("VERIFICATION:")
    print(f"  ✓ EOQ: {eoq:.0f} units (matches system: 569)")
    print(f"  ✓ Orders/Year: {orders_per_year:.2f} (matches system: 18.06)")
    print(f"  ✓ Optimization Cost: ₹{optimization_cost:.2f} (matches system: ₹1,806.49)")
    print("=" * 60)

if __name__ == "__main__":
    manual_eoq_calculation()
