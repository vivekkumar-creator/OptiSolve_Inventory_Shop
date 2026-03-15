#!/usr/bin/env python3
"""
Test all optimization strategies in OptiSolve
Compares EOQ vs Periodic vs Min-Max vs VEN-Critical strategies
"""

import sys
import os
os.environ['PYTHONIOENCODING'] = 'utf-8'
sys.stdout.reconfigure(encoding='utf-8')

import requests
import json
import pandas as pd
from datetime import datetime

BASE_URL = 'http://localhost:5000'

def test_all_strategies():
    """Test each optimization strategy"""
    
    print("\n" + "="*80)
    print("OptiSolve - ALL OPTIMIZATION STRATEGIES TEST")
    print("="*80 + "\n")
    
    # Upload inventory
    print("[STEP 1] Uploading Inventory Data...")
    with open('medical_inventory_500_fixed.csv', 'rb') as f:
        files = {'file': (f.name, f)}
        data = {'business_type': 'medical'}
        response = requests.post(f'{BASE_URL}/api/upload', files=files, data=data, timeout=30)
    
    if response.status_code != 200 or not response.json()['success']:
        print("[ERROR] Failed to upload inventory")
        return
    
    inv_data = response.json()['data']
    upload_id = inv_data['upload_id']
    print(f"[SUCCESS] Inventory loaded: {inv_data['total_items']} items")
    print(f"[INFO] Total Inventory Value: Rs. {inv_data['statistics']['total_inventory_value']:,.2f}\n")
    
    # Upload sales history
    print("[STEP 2] Uploading Sales History...")
    with open('medical_sales_full_year_500.csv', 'rb') as f:
        files = {'file': (f.name, f)}
        response = requests.post(f'{BASE_URL}/api/upload-sales-history', files=files, timeout=30)
    
    if response.status_code != 200 or not response.json()['success']:
        print("[ERROR] Failed to upload sales history")
        return
    
    sales_data = response.json()
    sales_id = sales_data['upload_id']
    print(f"[SUCCESS] Sales data loaded: {sales_data['total_transactions']} transactions\n")
    
    # Test each strategy
    strategies = ['eoq', 'periodic_monthly', 'periodic_quarterly', 'periodic_biannual', 'min_max', 'ven_critical']
    
    results_by_strategy = {}
    
    for strategy in strategies:
        print("="*80)
        print(f"STRATEGY: {strategy.upper()}")
        print("="*80)
        
        payload = {
            'upload_id': upload_id,
            'sales_history_id': sales_id,
            'business_type': 'medical',
            'ordering_strategy': strategy,
            'service_level': 95
        }
        
        print(f"Running optimization with {strategy} strategy...")
        response = requests.post(f'{BASE_URL}/api/optimize', json=payload, timeout=120)
        
        if response.status_code != 200:
            print(f"[ERROR] Optimization failed for {strategy}")
            print(response.text[:500])
            continue
        
        result = response.json()
        
        if not result['success']:
            print(f"[ERROR] {result.get('error', 'Unknown error')}")
            continue
        
        opt_results = result['optimization_results']
        summary = result['summary']
        
        results_by_strategy[strategy] = {
            'results': opt_results,
            'summary': summary
        }
        
        # Display strategy details
        print(f"\n[RESULTS for {strategy}]")
        print(f"  • Total Items Optimized: {summary['total_items']}")
        print(f"  • Total Annual Ordering Cost: Rs. {summary.get('total_annual_ordering_cost', 0):,.2f}")
        print(f"  • Total Annual Holding Cost: Rs. {summary.get('total_annual_holding_cost', 0):,.2f}")
        print(f"  • Total Annual Cost: Rs. {summary['total_annual_cost']:,.2f}")
        print(f"  • Total Orders Per Year: {summary['total_orders_per_year']:.0f}")
        print(f"  • Average Order Quantity: {summary.get('average_eoq', 'N/A')} units")
        
        # Show sample items
        print(f"\n[SAMPLE ITEMS - {strategy.upper()}]")
        for i, item in enumerate(opt_results[:3], 1):
            print(f"\n  Item {i}: {item['item_name']}")
            print(f"    • Unit Cost: Rs. {item['unit_cost']:.2f}")
            print(f"    • Order Quantity (EOQ): {item['eoq']:.0f} units")
            print(f"    • Reorder Point: {item['reorder_point']:.0f} units")
            print(f"    • Safety Stock: {item['safety_stock']:.0f} units")
            print(f"    • Annual Cost: Rs. {item['total_annual_cost']:.2f}")
            print(f"    • Orders/Year: {item['orders_per_year']:.2f}")
            if 'strategy_used' in item:
                print(f"    • Strategy Used: {item['strategy_used']}")
            if 'ven_class' in item:
                print(f"    • VEN Classification: {item['ven_class']}")
        
        print()
    
    # Comparison Analysis
    print("\n" + "="*80)
    print("STRATEGY COMPARISON ANALYSIS")
    print("="*80 + "\n")
    
    # Create comparison table
    comparison_data = []
    for strategy, data in results_by_strategy.items():
        summary = data['summary']
        comparison_data.append({
            'Strategy': strategy,
            'Total Annual Cost (Rs.)': summary['total_annual_cost'],
            'Orders/Year': summary['total_orders_per_year'],
            'Avg Order Size': summary.get('average_eoq', 0),
        })
    
    df_comparison = pd.DataFrame(comparison_data)
    df_comparison = df_comparison.sort_values('Total Annual Cost (Rs.)')
    
    print("Cost Comparison:")
    print("-" * 80)
    for idx, row in df_comparison.iterrows():
        cost = row['Total Annual Cost (Rs.)']
        strategy = row['Strategy'].upper()
        orders = row['Orders/Year']
        print(f"  {strategy:25} | Annual Cost: Rs. {cost:>12,.2f} | Orders/Year: {orders:>6.0f}")
    
    print("\nKey Insights:")
    print("-" * 80)
    
    # Calculate savings
    eoq_cost = results_by_strategy['eoq']['summary']['total_annual_cost']
    eoq_orders = results_by_strategy['eoq']['summary']['total_orders_per_year']
    
    for strategy, data in results_by_strategy.items():
        if strategy != 'eoq':
            summary = data['summary']
            cost_diff = summary['total_annual_cost'] - eoq_cost
            cost_pct = (cost_diff / eoq_cost) * 100
            order_diff = summary['total_orders_per_year'] - eoq_orders
            
            print(f"\n{strategy.upper()} vs EOQ:")
            print(f"  • Cost Difference: Rs. {abs(cost_diff):,.2f} ({cost_pct:+.1f}%)")
            print(f"  • Order Frequency Difference: {order_diff:+.0f} orders/year")
            
            if cost_diff > 0:
                print(f"  • Verdict: EOQ is BETTER by Rs. {abs(cost_diff):,.2f}/year")
            elif cost_diff < 0:
                print(f"  • Verdict: {strategy.upper()} is BETTER by Rs. {abs(cost_diff):,.2f}/year")
            else:
                print(f"  • Verdict: EQUIVALENT cost")
    
    # Strategy Recommendations
    print("\n" + "="*80)
    print("STRATEGY RECOMMENDATIONS")
    print("="*80 + "\n")
    
    print("EOQ (Economic Order Quantity):")
    print("  • BEST FOR: Items with consistent demand")
    print("  • ADVANTAGE: Mathematically optimal for total cost")
    print("  • USE WHEN: You want to minimize total ordering + holding costs")
    print(f"  • ANNUAL COST: Rs. {results_by_strategy['eoq']['summary']['total_annual_cost']:,.2f}\n")
    
    print("PERIODIC_MONTHLY (Order every month):")
    print("  • BEST FOR: Regular supplier deliveries")
    print("  • ADVANTAGE: Fixed ordering schedule (easier to manage)")
    print("  • USE WHEN: You have monthly supplier cycles or budget cycles")
    print(f"  • ANNUAL COST: Rs. {results_by_strategy['periodic_monthly']['summary']['total_annual_cost']:,.2f}\n")
    
    print("PERIODIC_QUARTERLY (Order every 3 months):")
    print("  • BEST FOR: Seasonal products or bulk discounts")
    print("  • ADVANTAGE: Fewer orders (cost savings on ordering)")
    print("  • USE WHEN: Suppliers offer quarterly discounts")
    print(f"  • ANNUAL COST: Rs. {results_by_strategy['periodic_quarterly']['summary']['total_annual_cost']:,.2f}\n")
    
    print("PERIODIC_BIANNUAL (Order every 6 months):")
    print("  • BEST FOR: Long shelf-life items or high discount items")
    print("  • ADVANTAGE: Minimum ordering frequency")
    print("  • USE WHEN: You have storage capacity and items don't expire quickly")
    print(f"  • ANNUAL COST: Rs. {results_by_strategy['periodic_biannual']['summary']['total_annual_cost']:,.2f}\n")
    
    print("MIN_MAX (Order when stock hits minimum):")
    print("  • BEST FOR: Manual inventory management")
    print("  • ADVANTAGE: Visual control (order when you see low stock)")
    print("  • USE WHEN: You have frequent manual inventory reviews")
    print(f"  • ANNUAL COST: Rs. {results_by_strategy['min_max']['summary']['total_annual_cost']:,.2f}\n")
    
    print("VEN_CRITICAL (Variable orders based on item importance):")
    print("  • BEST FOR: Mixed inventory with critical + non-critical items")
    print("  • ADVANTAGE: Critical items get frequent small orders, others bulk")
    print("  • USE WHEN: You have life-saving medicines + routine supplies")
    print(f"  • ANNUAL COST: Rs. {results_by_strategy['ven_critical']['summary']['total_annual_cost']:,.2f}\n")
    
    # Final Verdict
    print("\n" + "="*80)
    print("FINAL VERDICT")
    print("="*80 + "\n")
    
    best_cost_strategy = df_comparison.iloc[0]
    print(f"MOST COST-EFFECTIVE: {best_cost_strategy['Strategy'].upper()}")
    cost = best_cost_strategy['Total Annual Cost (Rs.)']
    print(f"Annual Cost: Rs. {cost:,.2f}")
    print(f"Orders Per Year: {best_cost_strategy['Orders/Year']:.0f}\n")
    
    print("RECOMMENDATION FOR YOUR MEDICAL SHOP:")
    if best_cost_strategy['Strategy'] == 'eoq':
        print("Use EOQ (Economic Order Quantity) strategy for:")
        print("  ✓ Optimal total cost")
        print("  ✓ Mathematically proven minimum")
        print("  ✓ Items with stable demand")
    else:
        strategy_name = best_cost_strategy['Strategy'].upper()
        eoq_cost_val = results_by_strategy['eoq']['summary']['total_annual_cost']
        best_cost_val = best_cost_strategy['Total Annual Cost (Rs.)']
        savings = eoq_cost_val - best_cost_val
        print(f"Consider {strategy_name} strategy:")
        print(f"  ✓ Saves Rs. {savings:,.2f} annually vs EOQ")
        print(f"  ✓ Simpler ordering schedule")
        print(f"  ✓ Better for your business model")
    
    print("\n" + "="*80)
    print("Test completed successfully")
    print("="*80 + "\n")

if __name__ == '__main__':
    try:
        test_all_strategies()
    except Exception as e:
        print(f"[ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
