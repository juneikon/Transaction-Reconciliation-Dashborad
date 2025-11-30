# Transaction Reconciliation System

Automates comparison between payment gateway transactions and internal accounting ledger.

## Quick Start

1. **Setup database:**
   ```bash
   python database/init_db.py
Generate report:

bash
python main.py
For quick testing:

bash
python main.py --quick


Features
Automated transaction matching
Mismatch detection and categorization
Excel report generation with formatting
High-risk transaction identification
Settlement delay tracking


File Structure
database/ - Database setup and sample data
sql/ - SQL queries for reconciliation
scripts/ - Python modules for processing
reports/ - Generated Excel reports (auto-created)


Notes
Uses SQLite for simplicity
Sample data includes intentional mismatches for testing
Reports are saved with timestamp in filename


TODO
Add email notifications
Support for multiple currencies
Web dashboard interface
Automated daily runs