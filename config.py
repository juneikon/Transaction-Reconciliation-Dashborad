# Configuration for reconciliation system
# TODO: Move sensitive data to environment variables

import os
from datetime import datetime

# Database settings
DB_PATH = 'data/transactions.db'
BACKUP_DIR = 'backups/'

# Reconciliation thresholds
AMOUNT_TOLERANCE = 0.02  # 2% tolerance for amount differences
SETTLEMENT_DELAY_WARNING = 3  # days
HIGH_VALUE_THRESHOLD = 500.00  # flag transactions over $500

# Report settings
REPORT_OUTPUT_DIR = 'reports/'
COMPANY_NAME = "ACME Corp"  # TODO: Make this configurable

# Email alerts (not implemented yet)
SEND_EMAIL_ALERTS = False
ALERT_RECIPIENTS = ['finance-team@acme.com']

# Feature flags
ENABLE_ADVANCED_ANALYTICS = True
CREATE_BACKUP_BEFORE_RECON = False  # TODO: Implement this

# Logging
LOG_LEVEL = 'INFO'
LOG_FILE = f"logs/recon_{datetime.now().strftime('%Y%m')}.log"

# Temporary workaround for currency rounding issues
ROUNDING_PRECISION = 2

# Added after currency conversion bug report
SUPPORTED_CURRENCIES = ['USD', 'EUR', 'GBP']  # TODO: Add more currencies