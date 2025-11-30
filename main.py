#!/usr/bin/env python3
"""
Main script for Transaction Reconciliation System
Run this to generate the monthly reconciliation report

Usage:
    python main.py [--quick] [--output filename.xlsx]
"""

import argparse
import sys
import os
import time
from datetime import datetime

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scripts.recon_engine import ReconciliationEngine
from scripts.excel_reports import ReconciliationReport
import config

def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description='Generate transaction reconciliation report')
    parser.add_argument('--quick', action='store_true', 
                       help='Use cached data for faster generation')
    parser.add_argument('--output', type=str,
                       help='Output filename for the Excel report')
    parser.add_argument('--no-email', action='store_true',
                       help='Skip email notification (not implemented yet)')
    return parser.parse_args()

def main():
    """Main execution function"""
    print("=" * 60)
    print("   TRANSACTION RECONCILIATION SYSTEM")
    print("=" * 60)
    
    args = parse_arguments()
    
    start_time = time.time()
    
    try:
        # Initialize components
        print("Initializing reconciliation engine...")
        engine = ReconciliationEngine()
        
        print("Running reconciliation...")
        if args.quick:
            recon_data = engine.run_reconciliation(force_refresh=False)
        else:
            recon_data = engine.run_reconciliation(force_refresh=True)
        
        if recon_data.empty:
            print("No data found! Check database setup.")
            return 1
        
        # Generate summary
        summary = engine.get_reconciliation_summary()
        
        print("\nRECONCILIATION SUMMARY:")
        print(f"   Total Transactions: {summary['total_transactions']:,}")
        print(f"   Success Rate: {summary['reconciled_percentage']}%")
        print(f"   Issues Found: {summary['mismatch_count']:,}")
        print(f"   Amount in Dispute: ${summary['total_amount_difference']:,.2f}")
        
        if summary['high_value_issues'] > 0:
            print(f"High Value Issues: {summary['high_value_issues']}")
        
        if summary['delayed_settlements_count'] > 0:
            print(f"Delayed Settlements: {summary['delayed_settlements_count']}")
        
        # Generate Excel report
        print("\n📋 Generating Excel report...")
        reporter = ReconciliationReport()
        report_path = reporter.generate_report(engine, args.output)
        
        if report_path and os.path.exists(report_path):
            file_size = os.path.getsize(report_path) / 1024 / 1024  # MB
            print(f"Report generated: {report_path} ({file_size:.1f} MB)")
            
            # Show high risk items
            high_risk = engine.find_high_risk_transactions()
            if not high_risk.empty:
                print(f"\nHIGH RISK ITEMS REQUIRING ATTENTION: {len(high_risk)}")
                for _, row in high_risk.head(5).iterrows():  # Show top 5
                    print(f"   - {row['reference_id']}: ${abs(row['amount_difference']):.2f} difference")
                
                if len(high_risk) > 5:
                    print(f"   ... and {len(high_risk) - 5} more")
        
        else:
            print("Report generation failed!")
            return 1
        
        # Performance metrics
        elapsed_time = time.time() - start_time
        print(f"\n⏱Completed in {elapsed_time:.1f} seconds")
        
        return 0
        
    except Exception as e:
        print(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)