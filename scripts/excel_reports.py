"""
Excel report generation for reconciliation results
Note: This uses openpyxl which seems to work better than xlsxwriter for our needs

History:
- v1: Basic DataFrame to Excel
- v2: Added formatting and multiple sheets  
- v3: Added charts after management request
- v4: Performance improvements for large datasets
"""

import pandas as pd
import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import PieChart, BarChart, Reference
from openpyxl.utils.dataframe import dataframe_to_rows
import logging
from datetime import datetime
import os

# TODO: Consider using XlsxWriter instead for better performance

class ReconciliationReport:
    """Generates the monthly reconciliation report that finance team loves"""
    
    def __init__(self, output_dir=None):
        self.output_dir = output_dir or 'reports/'
        self.logger = logging.getLogger('ExcelReports')
        
        # Create output directory if needed
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Color scheme - copied from company template
        self.colors = {
            'header_blue': '366092',
            'light_blue': 'D9E1F2', 
            'green': 'C6EFCE',
            'yellow': 'FFEB9C',
            'red': 'FFC7CE',
            'dark_red': 'FF0000'
        }
    
    def create_workbook(self):
        """Initialize workbook with basic styling"""
        wb = Workbook()
        # Remove default sheet - we'll create our own
        wb.remove(wb.active)
        return wb
    
    def add_executive_summary(self, wb, summary_data):
        """First sheet with high-level metrics"""
        ws = wb.create_sheet("Executive Summary", 0)
        
        # Title
        ws['A1'] = f"Transaction Reconciliation Report"
        ws['A1'].font = Font(size=16, bold=True)
        ws.merge_cells('A1:E1')
        
        ws['A2'] = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        ws['A2'].font = Font(italic=True)
        
        # Key metrics table
        metrics = [
            ["Overall Reconciliation Rate", f"{summary_data['reconciled_percentage']}%"],
            ["Total Transactions", summary_data['total_transactions']],
            ["Successful Reconciliations", summary_data['reconciled_count']],
            ["Issues Requiring Review", summary_data['mismatch_count']],
            ["Total Amount in Dispute", f"${summary_data['total_amount_difference']:,.2f}"],
            ["High Value Issues", summary_data['high_value_issues']],
            ["Delayed Settlements", summary_data['delayed_settlements_count']],
            ["Oldest Unresolved Issue", f"{summary_data['oldest_issue_days']} days"]
        ]
        
        for i, (label, value) in enumerate(metrics, start=4):
            ws[f'A{i}'] = label
            ws[f'B{i}'] = value
            
            # Color code based on values
            if label == "Overall Reconciliation Rate":
                if summary_data['reconciled_percentage'] > 95:
                    ws[f'B{i}'].fill = PatternFill(start_color=self.colors['green'], fill_type="solid")
                elif summary_data['reconciled_percentage'] > 85:
                    ws[f'B{i}'].fill = PatternFill(start_color=self.colors['yellow'], fill_type="solid")
                else:
                    ws[f'B{i}'].fill = PatternFill(start_color=self.colors['red'], fill_type="solid")
        
        # Status breakdown
        ws['A15'] = "Issues by Category"
        ws['A15'].font = Font(bold=True)
        
        row = 16
        for category, count in summary_data['status_breakdown'].items():
            ws[f'A{row}'] = category
            ws[f'B{row}'] = count
            row += 1
        
        self._apply_basic_styling(ws)
        return ws
    
    def add_detailed_reconciliation(self, wb, recon_df):
        """Detailed data sheet - this can get large"""
        if recon_df.empty:
            self.logger.warning("No data for detailed reconciliation sheet")
            return
        
        ws = wb.create_sheet("Detailed Reconciliation")
        
        # Add headers
        headers = list(recon_df.columns)
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = PatternFill(start_color=self.colors['header_blue'], fill_type="solid")
            cell.font = Font(color="FFFFFF", bold=True)
        
        # Add data with conditional formatting
        for row_idx, row_data in enumerate(dataframe_to_rows(recon_df, index=False, header=False), 2):
            for col_idx, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                
                # Highlight mismatches
                if col_idx == headers.index('reconciliation_status') + 1:  # Status column
                    if value != 'RECONCILED':
                        cell.fill = PatternFill(start_color=self.colors['yellow'], fill_type="solid")
                
                # Highlight large amount differences
                elif col_idx == headers.index('amount_difference') + 1:
                    if abs(value) > 100:
                        cell.fill = PatternFill(start_color=self.colors['red'], fill_type="solid")
                        cell.font = Font(color="FFFFFF", bold=True)
        
        self._apply_basic_styling(ws)
        self.logger.info(f"Added detailed data: {len(recon_df)} rows")
    
    def add_high_risk_sheet(self, wb, high_risk_df):
        """Sheet for urgent issues that need immediate attention"""
        if high_risk_df.empty:
            self.logger.info("No high-risk transactions found")
            return
        
        ws = wb.create_sheet("High Risk Items")
        
        ws['A1'] = "HIGH RISK TRANSACTIONS - REQUIRES IMMEDIATE ATTENTION"
        ws['A1'].font = Font(size=14, bold=True, color=self.colors['dark_red'])
        ws.merge_cells('A1:G1')
        
        # Add the high risk data
        if not high_risk_df.empty:
            for row_idx, row_data in enumerate(dataframe_to_rows(high_risk_df, index=False, header=True), 3):
                for col_idx, value in enumerate(row_data, 1):
                    cell = ws.cell(row=row_idx, column=col_idx, value=value)
                    
                    # Make entire row red for high priority
                    if row_idx > 3:  # Skip header row
                        cell.fill = PatternFill(start_color=self.colors['red'], fill_type="solid")
                        cell.font = Font(color="FFFFFF")
        
        self._apply_basic_styling(ws)
    
    def _apply_basic_styling(self, worksheet):
        """Apply consistent styling to a worksheet"""
        # Auto-adjust column widths (basic)
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
            worksheet.column_dimensions[column_letter].width = adjusted_width
        
        # Add borders to all cells
        thin_border = Border(left=Side(style='thin'), right=Side(style='thin'),
                           top=Side(style='thin'), bottom=Side(style='thin'))
        
        for row in worksheet.iter_rows():
            for cell in row:
                cell.border = thin_border
    
    def generate_report(self, recon_engine, output_filename=None):
        """Main method to generate the complete report"""
        self.logger.info("Starting report generation...")
        
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M")
            output_filename = f"reconciliation_report_{timestamp}.xlsx"
        
        output_path = os.path.join(self.output_dir, output_filename)
        
        try:
            # Get data
            summary = recon_engine.get_reconciliation_summary()
            recon_data = recon_engine.run_reconciliation()
            high_risk = recon_engine.find_high_risk_transactions()
            
            # Create workbook
            wb = self.create_workbook()
            
            # Add sheets
            self.add_executive_summary(wb, summary)
            self.add_detailed_reconciliation(wb, recon_data)
            self.add_high_risk_sheet(wb, high_risk)
            
            # TODO: Add charts sheet - management wants pretty graphs
            
            # Save
            wb.save(output_path)
            self.logger.info(f"Report generated successfully: {output_path}")
            
            return output_path
            
        except Exception as e:
            self.logger.error(f"Report generation failed: {e}")
            return None

# Quick test function
def test_report():
    """Test the report generation - I use this during development"""
    from recon_engine import ReconciliationEngine
    
    engine = ReconciliationEngine()
    reporter = ReconciliationReport()
    
    report_path = reporter.generate_report(engine)
    print(f"Test report created: {report_path}")

if __name__ == "__main__":
    test_report()