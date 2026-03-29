"""
Data Parsers for different file formats
Supports Excel, CSV, and Tally XML formats
"""

import pandas as pd
import xmltodict
import json
from datetime import datetime
import sys
import os

# Import sales forecasting module
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from sales_forecasting import prepare_demand_data, SalesTransactionParser
except ImportError:
    prepare_demand_data = None
    SalesTransactionParser = None


class DataParser:
    """Base class for data parsing"""
    
    def __init__(self, file_path):
        self.file_path = file_path
        self.data = None
    
    def parse(self):
        """Parse file and return standardized data"""
        raise NotImplementedError
    
    def validate_data(self, df):
        """Validate that required columns exist"""
        required_columns = ['item_name', 'demand']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            raise ValueError(f"Missing required columns: {missing_columns}")
        
        return True
    
    def standardize_data(self, df):
        """
        Standardize data to common format
        Expected columns: item_name, demand, unit_cost, current_stock, etc.
        """
        # Map common column name variations
        column_mappings = {
            'product': 'item_name',
            'product_name': 'item_name',
            'item': 'item_name',
            'name': 'item_name',
            'sales': 'demand',
            'quantity': 'demand',
            'qty': 'demand',
            'annual_demand': 'demand',  # Map annual_demand to demand
            'yearly_demand': 'demand',
            'price': 'unit_cost',
            'cost': 'unit_cost',
            'unit_price': 'unit_cost',
            'stock': 'current_stock',
            'inventory': 'current_stock',
            'on_hand': 'current_stock'
        }
        
        # Rename columns
        df_renamed = df.copy()
        for old_name, new_name in column_mappings.items():
            if old_name in df_renamed.columns and new_name not in df_renamed.columns:
                df_renamed.rename(columns={old_name: new_name}, inplace=True)
        
        # Ensure required columns exist with defaults
        if 'item_name' not in df_renamed.columns:
            raise ValueError("Could not find item/product name column")
        
        if 'demand' not in df_renamed.columns:
            df_renamed['demand'] = 0
        
        if 'unit_cost' not in df_renamed.columns:
            df_renamed['unit_cost'] = 0
        
        if 'current_stock' not in df_renamed.columns:
            df_renamed['current_stock'] = 0
        
        # Clean numeric columns
        numeric_columns = ['demand', 'unit_cost', 'current_stock']
        for col in numeric_columns:
            if col in df_renamed.columns:
                df_renamed[col] = pd.to_numeric(df_renamed[col], errors='coerce').fillna(0)
        
        return df_renamed


class ExcelParser(DataParser):
    """Parse Excel files (.xlsx, .xls)"""
    
    def parse(self):
        """Parse Excel file"""
        try:
            # Try to read the first sheet
            df = pd.read_excel(self.file_path, sheet_name=0)
            
            # Standardize column names
            df.columns = df.columns.str.lower().str.strip().str.replace(' ', '_')
            
            # Standardize data
            df_standardized = self.standardize_data(df)
            
            self.data = df_standardized
            return self.data
            
        except Exception as e:
            raise ValueError(f"Error parsing Excel file: {str(e)}")
    
    def parse_multiple_sheets(self):
        """Parse all sheets in Excel file"""
        try:
            excel_file = pd.ExcelFile(self.file_path)
            all_data = {}
            
            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(self.file_path, sheet_name=sheet_name)
                df.columns = df.columns.str.lower().str.strip().str.replace(' ', '_')
                df_standardized = self.standardize_data(df)
                all_data[sheet_name] = df_standardized
            
            return all_data
            
        except Exception as e:
            raise ValueError(f"Error parsing Excel sheets: {str(e)}")


class CSVParser(DataParser):
    """Parse CSV files"""
    
    def parse(self, encoding='utf-8', delimiter=','):
        """Parse CSV file"""
        try:
            # Try different encodings
            encodings = [encoding, 'utf-8', 'latin-1', 'iso-8859-1']
            df = None
            
            for enc in encodings:
                try:
                    df = pd.read_csv(self.file_path, encoding=enc, delimiter=delimiter)
                    break
                except UnicodeDecodeError:
                    continue
            
            if df is None:
                raise ValueError("Could not decode CSV file with any encoding")
            
            # Standardize column names
            df.columns = df.columns.str.lower().str.strip().str.replace(' ', '_')
            
            # Standardize data
            df_standardized = self.standardize_data(df)
            
            self.data = df_standardized
            return self.data
            
        except Exception as e:
            raise ValueError(f"Error parsing CSV file: {str(e)}")


class TallyParser(DataParser):
    """Parse Tally XML exports"""
    
    def parse(self):
        """Parse Tally XML file"""
        try:
            with open(self.file_path, 'r', encoding='utf-8') as file:
                xml_content = file.read()
            
            # Parse XML to dict
            data_dict = xmltodict.parse(xml_content)
            
            # Extract inventory data (Tally structure varies)
            items = self.extract_inventory_items(data_dict)
            
            # Convert to DataFrame
            df = pd.DataFrame(items)
            
            # Standardize data
            df_standardized = self.standardize_data(df)
            
            self.data = df_standardized
            return self.data
            
        except Exception as e:
            raise ValueError(f"Error parsing Tally XML file: {str(e)}")
    
    def extract_inventory_items(self, data_dict):
        """Extract inventory items from Tally XML structure"""
        items = []
        
        # Tally XML can have various structures - handle common ones
        # This is a simplified parser - real Tally XML is more complex
        
        try:
            # Try to find STOCKITEM elements
            if 'ENVELOPE' in data_dict:
                envelope = data_dict['ENVELOPE']
                if 'BODY' in envelope:
                    body = envelope['BODY']
                    
                    # Look for inventory data
                    if 'IMPORTDATA' in body:
                        import_data = body['IMPORTDATA']
                        if 'REQUESTDATA' in import_data:
                            request_data = import_data['REQUESTDATA']
                            
                            # Extract TALLYMESSAGE
                            if 'TALLYMESSAGE' in request_data:
                                messages = request_data['TALLYMESSAGE']
                                if not isinstance(messages, list):
                                    messages = [messages]
                                
                                for msg in messages:
                                    if 'STOCKITEM' in msg:
                                        stock_item = msg['STOCKITEM']
                                        item = self.parse_stock_item(stock_item)
                                        items.append(item)
            
            # If no items found, try alternative structure
            if not items:
                items = self.extract_generic_items(data_dict)
            
        except Exception as e:
            print(f"Warning: Error extracting Tally items: {e}")
        
        return items if items else [{'item_name': 'Sample Item', 'demand': 0, 'unit_cost': 0}]
    
    def parse_stock_item(self, stock_item):
        """Parse individual stock item from Tally"""
        item = {
            'item_name': stock_item.get('NAME', 'Unknown'),
            'current_stock': float(stock_item.get('CLOSINGBALANCE', 0)),
            'unit_cost': float(stock_item.get('RATE', 0)),
            'demand': 0  # Will be calculated from sales data
        }
        
        return item
    
    def extract_generic_items(self, data_dict):
        """Generic extraction for unknown Tally structure"""
        # Placeholder for generic extraction
        return []


class DataProcessor:
    """Process and prepare data for optimization"""
    
    def __init__(self, df):
        self.df = df
    
    def calculate_demand_statistics(self):
        """Calculate demand statistics for each item"""
        if 'demand' not in self.df.columns:
            return self.df
        
        df_with_stats = self.df.copy()
        
        # Add demand standard deviation (estimated as 5% of mean for estimated data, minimum 3 units)
        if 'demand_std' not in df_with_stats.columns:
            df_with_stats['demand_std'] = (df_with_stats['demand'] * 0.05).apply(lambda x: max(x, 3))
        else:
            # Ensure existing demand_std also has minimum
            df_with_stats['demand_std'] = df_with_stats['demand_std'].apply(lambda x: max(x, 3) if pd.notna(x) else max(df_with_stats['demand'].mean() * 0.05, 3))
        
        return df_with_stats
    
    def add_default_parameters(self, business_type='general'):
        """Add default optimization parameters based on business type"""
        df_with_params = self.df.copy()
        
        # Default parameters by business type
        defaults = {
            'textile': {
                'ordering_cost': 500,
                'holding_cost_rate': 0.15,
                'lead_time': 7,
                'service_level': 0.95
            },
            'medical': {
                'ordering_cost': 300,
                'holding_cost_rate': 0.20,
                'lead_time': 3,
                'service_level': 0.99
            },
            'restaurant': {
                'ordering_cost': 200,
                'holding_cost_rate': 0.25,
                'lead_time': 2,
                'service_level': 0.95
            },
            'retail': {
                'ordering_cost': 400,
                'holding_cost_rate': 0.18,
                'lead_time': 5,
                'service_level': 0.95
            },
            'general': {
                'ordering_cost': 350,
                'holding_cost_rate': 0.20,
                'lead_time': 5,
                'service_level': 0.95
            }
        }
        
        params = defaults.get(business_type, defaults['general'])
        
        # Add ordering cost
        if 'ordering_cost' not in df_with_params.columns:
            df_with_params['ordering_cost'] = params['ordering_cost']
        
        # Add holding cost (as percentage of unit cost)
        if 'holding_cost' not in df_with_params.columns:
            df_with_params['holding_cost'] = df_with_params['unit_cost'] * params['holding_cost_rate']
        
        # Add lead time
        if 'lead_time' not in df_with_params.columns:
            df_with_params['lead_time'] = params['lead_time']
        
        # Add service level
        if 'service_level' not in df_with_params.columns:
            df_with_params['service_level'] = params['service_level']
        
        return df_with_params
    
    def prepare_for_optimization(self, business_type='general'):
        """Complete data preparation pipeline"""
        # First, check if this is transaction data and calculate demand
        if prepare_demand_data:
            try:
                # Try to process as transaction data
                df_with_demand = prepare_demand_data(self.df, business_type)
                self.df = df_with_demand
            except Exception as e:
                print(f"Note: Processing as aggregated data (not transactional): {e}")
        
        # Apply intelligent demand estimation for any zero/missing demands
        self.df = self._estimate_zero_demands(business_type)
        
        df_processed = self.calculate_demand_statistics()
        df_processed = self.add_default_parameters(business_type)
        
        return df_processed
    
    def _estimate_zero_demands(self, business_type='general'):
        """
        Estimate demand for items where demand is zero or missing.
        Uses current stock as proxy based on business type turnover rates.
        """
        df_with_estimates = self.df.copy()
        
        # Stock turnover assumptions by business type (times per year)
        turnover_rates = {
            'textile': 4,           # 3-4 times/year
            'medical': 8,           # 6-10 times/year (faster turnover for medicines)
            'restaurant': 24,       # 2 times/month (very fast)
            'retail': 12,           # ~1 time/month
            'general': 6            # Default assumption
        }
        
        # Business-type default demands
        default_demands = {
            'textile': 300,
            'medical': 150,
            'restaurant': 400,
            'retail': 200,
            'general': 100
        }
        
        turnover = turnover_rates.get(business_type, 6)
        default_demand = default_demands.get(business_type, 100)
        
        # For each item with zero or missing demand, estimate based on stock
        for idx, row in df_with_estimates.iterrows():
            demand = row.get('demand', 0)
            
            # If demand is zero or NaN, estimate from stock
            if pd.isna(demand) or demand == 0:
                current_stock = float(row.get('current_stock', 0))
                
                if current_stock > 0:
                    # Estimate: stock * turnover rate
                    estimated_demand = current_stock * turnover
                    df_with_estimates.at[idx, 'demand'] = max(estimated_demand, 10)  # Minimum 10 units
                else:
                    # Use business-type default if no stock data
                    df_with_estimates.at[idx, 'demand'] = default_demand
            
            # Always ensure demand_std is set with minimum value
            current_demand_std = row.get('demand_std', 0)
            current_demand = df_with_estimates.at[idx, 'demand']
            
            if pd.isna(current_demand_std) or current_demand_std == 0:
                # For estimated demand (no actual sales data), use conservative 5% variability
                # This prevents inflated safety stock when only stock-based estimation is used
                df_with_estimates.at[idx, 'demand_std'] = max(current_demand * 0.05, 3)
        
        return df_with_estimates
    
    def to_optimization_format(self):
        """Convert DataFrame to list of dicts for optimizer"""
        items_data = []
        
        for _, row in self.df.iterrows():
            item_data = {
                'name': row['item_name'] if 'item_name' in row.index else 'Unknown',
                'item_name': row['item_name'] if 'item_name' in row.index else 'Unknown',  # Add both for compatibility
                'demand': row['demand'] if 'demand' in row.index else 0,
                'unit_cost': row['unit_cost'] if 'unit_cost' in row.index else 0,
                'ordering_cost': row['ordering_cost'] if 'ordering_cost' in row.index else 350,
                'holding_cost': row['holding_cost'] if 'holding_cost' in row.index else (row['unit_cost'] if 'unit_cost' in row.index else 0) * 0.2,
                'lead_time': row['lead_time'] if 'lead_time' in row.index else 5,
                'service_level': row['service_level'] if 'service_level' in row.index else 0.95,
                'demand_std': row['demand_std'] if 'demand_std' in row.index else (row['demand'] if 'demand' in row.index else 0) * 0.2,
                'current_stock': row['current_stock'] if 'current_stock' in row.index else 0,
                'shelf_life_days': row['shelf_life_days'] if 'shelf_life_days' in row.index else None
            }
            items_data.append(item_data)
        
        return items_data


def detect_file_type(file_path):
    """Detect file type from extension"""
    if file_path.endswith(('.xlsx', '.xls')):
        return 'excel'
    elif file_path.endswith('.csv'):
        return 'csv'
    elif file_path.endswith('.xml'):
        return 'tally'
    else:
        raise ValueError(f"Unsupported file type: {file_path}")


def parse_file(file_path, file_type=None):
    """
    Parse file and return standardized DataFrame
    
    Args:
        file_path: Path to file
        file_type: 'excel', 'csv', or 'tally' (auto-detected if None)
    
    Returns:
        pandas DataFrame with standardized columns
    """
    if file_type is None:
        file_type = detect_file_type(file_path)
    
    parsers = {
        'excel': ExcelParser,
        'csv': CSVParser,
        'tally': TallyParser
    }
    
    parser_class = parsers.get(file_type)
    if not parser_class:
        raise ValueError(f"Unsupported file type: {file_type}")
    
    parser = parser_class(file_path)
    data = parser.parse()
    
    return data
