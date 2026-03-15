#!/usr/bin/env python3
"""
Comprehensive test script for OptiSolve Application
Tests all functions and verifies optimization values
"""

import sys
import os

# Set UTF-8 encoding for console
os.environ['PYTHONIOENCODING'] = 'utf-8'
sys.stdout.reconfigure(encoding='utf-8')

import requests
import json
import time
import subprocess
import pandas as pd
from datetime import datetime

# Color codes for output
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
RESET = '\033[0m'

BASE_URL = 'http://localhost:5000'

def print_section(title):
    print(f"\n{BLUE}{'='*70}")
    print(f"{BLUE}{title.center(70)}")
    print(f"{BLUE}{'='*70}{RESET}\n")

def print_success(msg):
    print(f"{GREEN}[SUCCESS] {msg}{RESET}")

def print_error(msg):
    print(f"{RED}[ERROR] {msg}{RESET}")

def print_info(msg):
    print(f"{YELLOW}[INFO] {msg}{RESET}")

def verify_app_running():
    """Verify Flask app is running"""
    print_section("STEP 1: Verifying App Status")
    try:
        response = requests.get(f'{BASE_URL}/api/health', timeout=5)
        if response.status_code == 200:
            print_success("App is running and healthy")
            print_info(f"Response: {response.json()}")
            return True
        else:
            print_error(f"App returned status code {response.status_code}")
            return False
    except Exception as e:
        print_error(f"Cannot connect to app: {str(e)}")
        return False

def test_inventory_upload():
    """Test inventory file upload"""
    print_section("STEP 2: Testing Inventory File Upload")
    
    inventory_file = 'medical_inventory_500_fixed.csv'
    
    if not os.path.exists(inventory_file):
        print_error(f"Inventory file not found: {inventory_file}")
        return None
    
    try:
        with open(inventory_file, 'rb') as f:
            files = {'file': (inventory_file, f)}
            data = {'business_type': 'medical'}
            response = requests.post(f'{BASE_URL}/api/upload', files=files, data=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            if result['success']:
                print_success(f"Inventory file uploaded successfully")
                data_summary = result['data']
                print_info(f"Total Items: {data_summary['total_items']}")
                print_info(f"Total Inventory Value: Rs. {data_summary['statistics']['total_inventory_value']:.2f}")
                print_info(f"Average Unit Cost: Rs. {data_summary['statistics']['average_unit_cost']:.2f}")
                print_info(f"Total Demand: {data_summary['statistics']['total_demand']:.0f} units")
                print_info(f"Upload ID: {data_summary['upload_id']}")
                print_info(f"Columns: {', '.join(data_summary['columns'][:5])}... (showing first 5)")
                
                # Show sample data
                print(f"\n{BLUE}Sample Data Preview:{RESET}")
                for i, record in enumerate(data_summary['preview'][:3]):
                    print(f"  Item {i+1}: {record.get('item_name', 'N/A')} | Unit Cost: Rs. {record.get('unit_cost', 0):.2f} | Stock: {record.get('current_stock', 0)}")
                
                return data_summary
            else:
                print_error(f"Upload failed: {result.get('error', 'Unknown error')}")
                return None
        else:
            print_error(f"Server error: {response.status_code}")
            print_error(response.text)
            return None
    
    except Exception as e:
        print_error(f"Upload error: {str(e)}")
        return None

def test_sales_upload():
    """Test sales history file upload"""
    print_section("STEP 3: Testing Sales History Upload")
    
    sales_file = 'medical_sales_full_year_500.csv'
    
    if not os.path.exists(sales_file):
        print_error(f"Sales file not found: {sales_file}")
        return None
    
    try:
        with open(sales_file, 'rb') as f:
            files = {'file': (sales_file, f)}
            response = requests.post(f'{BASE_URL}/api/upload-sales-history', files=files, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            if result['success']:
                print_success("Sales history file uploaded successfully")
                print_info(f"Total Transactions: {result['total_transactions']}")
                print_info(f"Unique Items with Sales: {result['items_count']}")
                print_info(f"Date Range: {result['date_range']['start']} to {result['date_range']['end']}")
                print_info(f"Upload ID: {result['upload_id']}")
                
                # Show forecast sample
                if 'forecasts' in result and result['forecasts']:
                    print(f"\n{BLUE}Demand Forecasts (first 3):{RESET}")
                    for i, forecast in enumerate(result['forecasts'][:3]):
                        print(f"  {forecast.get('item_name', 'N/A')}: Annual Forecast = {forecast.get('annual_demand_forecast', 0):.0f} units")
                
                return result
            else:
                print_error(f"Upload failed: {result.get('error', 'Unknown error')}")
                return None
        else:
            print_error(f"Server error: {response.status_code}")
            return None
    
    except Exception as e:
        print_error(f"Upload error: {str(e)}")
        return None

def test_optimization(upload_id, sales_id):
    """Test optimization"""
    print_section("STEP 4: Running Optimization")
    
    try:
        payload = {
            'upload_id': upload_id,
            'sales_history_id': sales_id,
            'business_type': 'medical',
            'ordering_strategy': 'eoq',
            'service_level': 95
        }
        
        print_info("Sending optimization request...")
        response = requests.post(f'{BASE_URL}/api/optimize', json=payload, timeout=120)
        
        if response.status_code == 200:
            result = response.json()
            if result['success']:
                print_success("Optimization completed successfully")
                
                summary = result.get('summary', {})
                print_info(f"Total Items Optimized: {summary.get('total_items', 0)}")
                print_info(f"Total Annual Ordering Cost: Rs. {summary.get('total_annual_ordering_cost', 0):.2f}")
                print_info(f"Total Annual Holding Cost: Rs. {summary.get('total_annual_holding_cost', 0):.2f}")
                print_info(f"Total Annual Cost (Ordering + Holding): Rs. {summary.get('total_annual_cost', 0):.2f}")
                print_info(f"Total Orders Per Year: {summary.get('total_orders_per_year', 0):.0f}")
                
                # Show ABC analysis
                abc = result.get('abc_analysis', {})
                print(f"\n{BLUE}ABC Analysis:{RESET}")
                if isinstance(abc, dict):
                    print_info(f"Category A Items (80% value): {abc.get('a_items', 0)} items")
                    print_info(f"Category B Items (15% value): {abc.get('b_items', 0)} items")
                    print_info(f"Category C Items (5% value): {abc.get('c_items', 0)} items")
                elif isinstance(abc, list):
                    a_count = sum(1 for item in abc if item.get('abc_class') == 'A')
                    b_count = sum(1 for item in abc if item.get('abc_class') == 'B')
                    c_count = sum(1 for item in abc if item.get('abc_class') == 'C')
                    print_info(f"Category A Items (80% value): {a_count} items")
                    print_info(f"Category B Items (15% value): {b_count} items")
                    print_info(f"Category C Items (5% value): {c_count} items")
                
                # Show sample results
                print(f"\n{BLUE}Sample Optimization Results (first 5 items):{RESET}")
                results = result.get('optimization_results', [])
                
                for i, item_result in enumerate(results[:5]):
                    print(f"\n  Item {i+1}: {item_result.get('item_name', 'N/A')}")
                    print(f"    • Unit Cost: Rs. {item_result.get('unit_cost', 0):.2f}")
                    print(f"    • Current Stock: {item_result.get('current_stock', 0)} units")
                    print(f"    • EOQ (Economic Order Quantity): {item_result.get('eoq', 0):.0f} units")
                    print(f"    • Reorder Point: {item_result.get('reorder_point', 0):.0f} units")
                    print(f"    • Safety Stock: {item_result.get('safety_stock', 0):.0f} units")
                    print(f"    • Total Annual Cost: Rs. {item_result.get('total_annual_cost', 0):.2f}")
                    print(f"    • Orders Per Year: {item_result.get('orders_per_year', 0):.2f}")
                    print(f"    • ABC Class: {item_result.get('abc_class', 'N/A')}")
                
                return result
            else:
                print_error(f"Optimization failed: {result.get('error', 'Unknown error')}")
                return None
        else:
            print_error(f"Server error: {response.status_code}")
            print_error(response.text[:500])
            return None
    
    except Exception as e:
        print_error(f"Optimization error: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

def validate_optimization_values(opt_result):
    """Validate optimization calculations"""
    print_section("STEP 5: Validating Optimization Values")
    
    results = opt_result.get('optimization_results', [])
    
    all_valid = True
    validation_count = 0
    
    for item in results[:10]:  # Validate first 10 items in detail
        item_name = item.get('item_name')
        eoq = item.get('eoq', 0)
        reorder_point = item.get('reorder_point', 0)
        safety_stock = item.get('safety_stock', 0)
        unit_cost = item.get('unit_cost', 0)
        current_stock = item.get('current_stock', 0)
        annual_cost = item.get('total_annual_cost', 0)
        
        # Validation checks
        errors = []
        
        if eoq <= 0:
            errors.append(f"EOQ is {eoq} (should be > 0)")
        
        if reorder_point < 0:
            errors.append(f"Reorder point is {reorder_point} (should be >= 0)")
        
        if safety_stock < 0:
            errors.append(f"Safety stock is {safety_stock} (should be >= 0)")
        
        if unit_cost <= 0:
            errors.append(f"Unit cost is Rs. {unit_cost} (should be > 0)")
        
        if current_stock < 0:
            errors.append(f"Current stock is {current_stock} (should be >= 0)")
        
        if annual_cost < 0:
            errors.append(f"Annual cost is Rs. {annual_cost} (should be >= 0)")
        
        if errors:
            print_error(f"{item_name}:")
            for error in errors:
                print(f"    - {error}")
            all_valid = False
        else:
            print_success(f"{item_name}: All values valid")
            print_info(f"  EOQ={eoq:.0f} units, ReorderPt={reorder_point:.0f}, SafetyStock={safety_stock:.0f}, Cost=Rs.{annual_cost:.2f}")
        
        validation_count += 1
    
    if all_valid:
        print_success(f"All {validation_count} validated items have correct values")
    else:
        print_error(f"Some validation errors found in {validation_count} items")
    
    return all_valid

def verify_data_integrity():
    """Verify input data integrity"""
    print_section("STEP 6: Verifying Data Integrity")
    
    # Check inventory file
    try:
        df_inv = pd.read_csv('medical_inventory_500_fixed.csv')
        print_success(f"Inventory file loaded: {len(df_inv)} items, {len(df_inv.columns)} columns")
        
        # Check for required columns
        required_cols = ['item_name', 'unit_cost', 'current_stock', 'demand', 'reorder_level', 'max_stock']
        missing = [col for col in required_cols if col not in df_inv.columns]
        if missing:
            print_error(f"Missing columns in inventory: {missing}")
        else:
            print_success(f"All required columns present in inventory")
        
        # Check for null values
        nulls = df_inv[required_cols].isnull().sum()
        if nulls.sum() > 0:
            print_error(f"Found null values: {nulls[nulls > 0].to_dict()}")
        else:
            print_success(f"No null values in required columns")
        
        # Check numeric values
        print_info(f"Inventory Statistics:")
        print_info(f"  • Unit Cost: Min=Rs.{df_inv['unit_cost'].min():.2f}, Max=Rs.{df_inv['unit_cost'].max():.2f}, Mean=Rs.{df_inv['unit_cost'].mean():.2f}")
        print_info(f"  • Demand: Min={df_inv['demand'].min():.0f}, Max={df_inv['demand'].max():.0f}, Mean={df_inv['demand'].mean():.0f}")
        print_info(f"  • Current Stock: Min={df_inv['current_stock'].min()}, Max={df_inv['current_stock'].max()}, Mean={df_inv['current_stock'].mean():.0f}")
        
    except Exception as e:
        print_error(f"Error reading inventory file: {str(e)}")
    
    # Check sales file
    try:
        df_sales = pd.read_csv('medical_sales_full_year_500.csv')
        print_success(f"Sales file loaded: {len(df_sales)} transactions")
        
        # Check required columns
        required_cols = ['date', 'item_name', 'quantity_sold']
        missing = [col for col in required_cols if col not in df_sales.columns]
        if missing:
            print_error(f"Missing columns in sales: {missing}")
        else:
            print_success(f"All required columns present in sales data")
        
        # Parse dates
        df_sales['date'] = pd.to_datetime(df_sales['date'])
        print_info(f"Sales date range: {df_sales['date'].min().date()} to {df_sales['date'].max().date()}")
        print_info(f"Unique items sold: {df_sales['item_name'].nunique()}")
        print_info(f"Average items per transaction: {df_sales.groupby('date')['quantity_sold'].sum().mean():.1f}")
        
    except Exception as e:
        print_error(f"Error reading sales file: {str(e)}")

def run_performance_test():
    """Test performance metrics"""
    print_section("STEP 7: Performance Testing")
    
    try:
        # Time a simple health check
        start = time.time()
        requests.get(f'{BASE_URL}/api/health')
        elapsed = (time.time() - start) * 1000
        
        if elapsed < 100:
            print_success(f"Health check: {elapsed:.2f}ms (Excellent)")
        elif elapsed < 500:
            print_info(f"Health check: {elapsed:.2f}ms (Good)")
        else:
            print_error(f"Health check: {elapsed:.2f}ms (Slow)")
        
    except Exception as e:
        print_error(f"Performance test failed: {str(e)}")

def generate_test_report(opt_result):
    """Generate comprehensive test report"""
    print_section("FINAL TEST REPORT")
    
    if not opt_result:
        print_error("No optimization results available for report")
        return
    
    # Summary statistics
    summary = opt_result.get('summary', {})
    results = opt_result.get('optimization_results', [])
    
    print(f"\n{BLUE}OPTIMIZATION SUMMARY:{RESET}")
    print(f"  Total Items Optimized: {summary.get('total_items', 0)}")
    print(f"  Total Annual Ordering Cost: Rs. {summary.get('total_annual_ordering_cost', 0):,.2f}")
    print(f"  Total Annual Holding Cost: Rs. {summary.get('total_annual_holding_cost', 0):,.2f}")
    print(f"  Total Annual Cost (Combined): Rs. {summary.get('total_annual_cost', 0):,.2f}")
    print(f"  Total Orders Per Year: {summary.get('total_orders_per_year', 0):.0f}")
    
    # Category breakdown
    abc = opt_result.get('abc_analysis', {})
    print(f"\n{BLUE}ABC ANALYSIS:{RESET}")
    if isinstance(abc, dict):
        print(f"  Category A (High Value): {abc.get('a_items', 0)} items - {abc.get('a_percentage', 0):.1f}% of value")
        print(f"  Category B (Medium Value): {abc.get('b_items', 0)} items - {abc.get('b_percentage', 0):.1f}% of value")
        print(f"  Category C (Low Value): {abc.get('c_items', 0)} items - {abc.get('c_percentage', 0):.1f}% of value")
    elif isinstance(abc, list):
        a_count = sum(1 for item in abc if item.get('abc_class') == 'A')
        b_count = sum(1 for item in abc if item.get('abc_class') == 'B')
        c_count = sum(1 for item in abc if item.get('abc_class') == 'C')
        print(f"  Category A (High Value): {a_count} items")
        print(f"  Category B (Medium Value): {b_count} items")
        print(f"  Category C (Low Value): {c_count} items")
    
    # Top 5 items by annual cost
    top_items = sorted(results, key=lambda x: x.get('total_annual_cost', 0), reverse=True)[:5]
    print(f"\n{BLUE}TOP 5 ITEMS BY ANNUAL COST:{RESET}")
    for i, item in enumerate(top_items, 1):
        print(f"  {i}. {item.get('item_name', 'N/A')}")
        print(f"     • Annual Cost: Rs. {item.get('total_annual_cost', 0):,.2f}")
        print(f"     • EOQ: {item.get('eoq', 0):.0f} units")
        print(f"     • Reorder Point: {item.get('reorder_point', 0):.0f}")
    
    # Validation summary
    print(f"\n{BLUE}DATA VALIDATION:{RESET}")
    valid_items = sum(1 for r in results if r.get('eoq', 0) > 0 and r.get('total_annual_cost', 0) >= 0)
    print_success(f"{valid_items}/{len(results)} items have valid optimization values")
    
    print(f"\n{BLUE}Test completed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{RESET}\n")

def main():
    """Main test execution"""
    print(f"\n{BLUE}")
    print("=" * 70)
    print("OptiSolve Comprehensive Application Test".center(70))
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}".center(70))
    print("=" * 70)
    print(f"{RESET}\n")
    
    # Step 1: Verify app is running
    if not verify_app_running():
        print_error("\nCannot proceed without running app. Please start the Flask app.")
        sys.exit(1)
    
    # Step 2: Verify data integrity
    verify_data_integrity()
    
    # Step 3: Test inventory upload
    inv_data = test_inventory_upload()
    if not inv_data:
        print_error("Cannot proceed without successful inventory upload")
        sys.exit(1)
    
    # Step 4: Test sales upload
    sales_data = test_sales_upload()
    if not sales_data:
        print_error("Cannot proceed without successful sales upload")
        sys.exit(1)
    
    # Step 5: Run optimization
    opt_result = test_optimization(inv_data['upload_id'], sales_data['upload_id'])
    if not opt_result:
        print_error("Optimization failed")
        sys.exit(1)
    
    # Step 6: Validate optimization values
    validate_optimization_values(opt_result)
    
    # Step 7: Performance test
    run_performance_test()
    
    # Generate final report
    generate_test_report(opt_result)
    
    print(f"{BLUE}Test completed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{RESET}\n")

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print_error("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print_error(f"\n\nUnexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
