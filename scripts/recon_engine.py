#!/usr/bin/env python3
"""
Transaction Reconciliation Engine
Handles matching gateway transactions with internal ledger entries

Author: dev@acme.com
Start Date: 2023-11-15
"""

import sqlite3
import pandas as pd
import logging
from datetime import datetime, timedelta
import os
import sys

# Add parent directory to path so we can import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

class ReconciliationEngine:
    """
    Main reconciliation logic. This has evolved quite a bit since v1.
    """
    
    def __init__(self, db_path=None):
        self.db_path = db_path or config.DB_PATH
        self.setup_logging()
        self.logger.info("Reconciliation engine initialized")
        
        # Cache for performance - added after slow report generation complaints
        self._recon_cache = None
        self._cache_timestamp = None
        
    def setup_logging(self):
        """Basic logging setup - TODO: Improve this"""
        logging.basicConfig(
            level=getattr(logging, config.LOG_LEVEL),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('reconciliation.log'),
                logging.StreamHandler()  # Also print to console
            ]
        )
        self.logger = logging.getLogger('ReconciliationEngine')
    
    def get_db_connection(self):
        """Get database connection with error handling"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row  # So we can access columns by name
            return conn
        except sqlite3.Error as e:
            self.logger.error(f"Database connection failed: {e}")
            raise
    
    def run_reconciliation(self, force_refresh=False):
        """
        Main reconciliation method. Returns DataFrame with results.
        Has caching because the query can be slow with large datasets.
        """
        # Use cache if available and recent (5 minutes)
        if (not force_refresh and self._recon_cache is not None and 
            self._cache_timestamp and 
            (datetime.now() - self._cache_timestamp).seconds < 300):
            self.logger.info("Using cached reconciliation results")
            return self._recon_cache.copy()
        
        self.logger.info("Running fresh reconciliation...")
        
        try:
            # Read SQL from file
            sql_file = os.path.join('sql', 'recon_queries.sql')
            with open(sql_file, 'r') as f:
                query = f.read()
            
            # Remove comments for execution 
            query = '\n'.join([line for line in query.split('\n') if not line.strip().startswith('--')])
            
            conn = self.get_db_connection()
            df = pd.read_sql_query(query, conn)
            conn.close()
            
            # Cache the results
            self._recon_cache = df.copy()
            self._cache_timestamp = datetime.now()
            
            self.logger.info(f"Reconciliation completed: {len(df)} records processed")
            return df
            
        except Exception as e:
            self.logger.error(f"Reconciliation failed: {e}")
            # Return empty DataFrame with expected columns to avoid crashes
            return pd.DataFrame()
    
    def get_reconciliation_summary(self):
        """Generate summary stats for reporting"""
        df = self.run_reconciliation()
        
        if df.empty:
            return {'error': 'No data available'}
        
        total = len(df)
        reconciled = len(df[df['reconciliation_status'] == 'RECONCILED'])
        mismatches = total - reconciled
        
        # Breakdown by category
        status_counts = df['reconciliation_status'].value_counts().to_dict()
        
        # Financial impact
        total_amount_diff = df['amount_difference'].abs().sum()
        high_value_issues = len(df[df['mismatch_category'] == 'HIGH_VALUE_MISMATCH'])
        
        # Settlement delays
        delayed_settlements = df[df['settlement_delay_days'] > config.SETTLEMENT_DELAY_WARNING]
        
        summary = {
            'timestamp': datetime.now().isoformat(),
            'total_transactions': total,
            'reconciled_count': reconciled,
            'reconciled_percentage': round((reconciled / total) * 100, 1) if total > 0 else 0,
            'mismatch_count': mismatches,
            'status_breakdown': status_counts,
            'total_amount_difference': round(total_amount_diff, 2),
            'high_value_issues': high_value_issues,
            'delayed_settlements_count': len(delayed_settlements),
            'oldest_issue_days': int(df['age_days'].max()) if not df.empty else 0
        }
        
        return summary
    
    def find_high_risk_transactions(self):
        """
        Find transactions that need immediate attention.
        This was added after the finance team asked for prioritization.
        """
        df = self.run_reconciliation()
        
        if df.empty:
            return pd.DataFrame()
        
        # Business rules for high risk:
        # 1. Large amount differences
        # 2. Missing transactions older than 7 days  
        # 3. Settlement delays over 5 days
        high_risk = df[
            (df['review_priority'] == 1) |
            (df['mismatch_category'].str.contains('STALE')) |
            (df['settlement_delay_days'] > 5)
        ].copy()
        
        return high_risk
    
    # TODO: Add method to export reconciliation results
    # TODO: Add method to manually mark transactions as reconciled
    # TODO: Add currency conversion support (for international transactions)

def quick_test():
    """Quick test function I use during development"""
    engine = ReconciliationEngine()
    summary = engine.get_reconciliation_summary()
    print("Reconciliation Summary:")
    for key, value in summary.items():
        print(f"  {key}: {value}")

if __name__ == "__main__":
    quick_test()