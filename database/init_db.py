import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import random
import os
from pathlib import Path

# TODO: Move this to config later
DB_PATH = 'data/transactions.db'

def setup_database():
    """Initialize database with tables. Drops existing ones because we're in dev"""
    print("Setting up database...")
    
    # Create data directory if it doesn't exist
    Path('data').mkdir(exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Drop tables if exist - we're rebuilding
    cursor.execute("DROP TABLE IF EXISTS payment_gateway_transactions")
    cursor.execute("DROP TABLE IF EXISTS internal_ledger")
    
    # Create payment gateway table - with some questionable field sizes
    cursor.execute('''
        CREATE TABLE payment_gateway_transactions (
            gateway_id TEXT PRIMARY KEY,
            transaction_date DATE,
            amount DECIMAL(10,2),
            customer_id TEXT,
            status TEXT,
            gateway_reference TEXT,  -- maps to our internal ref
            settlement_date DATE,    -- when money actually moves
            payment_method TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Internal ledger 
    cursor.execute('''
        CREATE TABLE internal_ledger (
            ledger_id TEXT PRIMARY KEY,
            transaction_date DATE,
            amount DECIMAL(10,2),
            customer_id TEXT,
            status TEXT,             -- matches gateway status hopefully
            gateway_reference TEXT,  -- can be null for manual entries
            reconciled_date DATE,    -- when we matched it
            account_code TEXT,       -- our internal accounting code
            notes TEXT,              -- manual adjustments
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Indexes - added after performance issues
    cursor.execute('CREATE INDEX idx_gateway_ref ON payment_gateway_transactions(gateway_reference)')
    cursor.execute('CREATE INDEX idx_ledger_ref ON internal_ledger(gateway_reference)')
    cursor.execute('CREATE INDEX idx_transaction_date ON payment_gateway_transactions(transaction_date)')
    
    conn.commit()
    conn.close()
    
    print("Database tables created")

def generate_test_data(num_records=800):
    """Generate somewhat realistic test data with intentional mismatches"""
    print(f"Generating {num_records} test records...")
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Clear existing data
    cursor.execute("DELETE FROM payment_gateway_transactions")
    cursor.execute("DELETE FROM internal_ledger")
    
    gateway_data = []
    ledger_data = []
    
    # Common customers and references
    customers = [f"CUST{1000 + i}" for i in range(200)]
    payment_methods = ['credit_card', 'debit_card', 'paypal', 'bank_transfer']
    statuses = ['completed', 'pending', 'failed', 'reversed', 'refunded']
    
    # Generate gateway transactions
    for i in range(num_records):
        trans_date = datetime.now() - timedelta(days=random.randint(0, 60))
        amount = round(random.uniform(5.99, 2499.99), 2)
        
        # Create some patterns: higher amounts on weekdays, lower on weekends
        if trans_date.weekday() >= 5:  # weekend
            amount = round(random.uniform(5.99, 499.99), 2)
        
        status = random.choice(statuses)
        customer = random.choice(customers)
        
        gateway_data.append((
            f"GW{2024}{str(i).zfill(5)}",  # GW202400001 format
            trans_date.date(),
            amount,
            customer,
            status,
            f"REF{random.randint(100000, 999999)}",
            (trans_date + timedelta(days=random.randint(1, 5))).date() if status == 'completed' else None,
            random.choice(payment_methods)
        ))
    
    # Insert gateway data
    cursor.executemany('''
        INSERT INTO payment_gateway_transactions 
        (gateway_id, transaction_date, amount, customer_id, status, gateway_reference, settlement_date, payment_method)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', gateway_data)
    
    print(f"Added {len(gateway_data)} gateway transactions")
    
    # Generate ledger entries - with some mismatches
    ledger_count = int(num_records * 0.92)  # 8% missing in ledger
    for i in range(ledger_count):
        trans_date = datetime.now() - timedelta(days=random.randint(0, 60))
        base_amount = round(random.uniform(5.99, 2499.99), 2)
        
        # Create mismatches
        if i % 40 == 0:  # 2.5% have amount differences
            amount = base_amount * 1.07  # 7% higher
        elif i % 50 == 0:  # 2% have fees deducted
            amount = base_amount * 0.97  # 3% lower
        else:
            amount = base_amount
            
        status = random.choice(['posted', 'pending', 'reversed', 'cancelled', 'completed'])  # Different status names
        
        # Some ledger entries don't have gateway references (manual entries)
        gateway_ref = f"REF{random.randint(100000, 999999)}" if random.random() > 0.05 else None
        
        ledger_data.append((
            f"LED{2024}{str(i).zfill(5)}",
            trans_date.date(),
            amount,
            random.choice(customers),
            status,
            gateway_ref,
            (trans_date + timedelta(days=1)).date(),
            random.choice(['4010', '4020', '4030', '4040']),
            "Auto-generated test data" if i % 20 == 0 else None
        ))
    
    cursor.executemany('''
        INSERT INTO internal_ledger 
        (ledger_id, transaction_date, amount, customer_id, status, gateway_reference, reconciled_date, account_code, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', ledger_data)
    
    print(f"Added {len(ledger_data)} ledger entries")
    
    conn.commit()
    
    # Quick validation
    cursor.execute("SELECT COUNT(*) FROM payment_gateway_transactions")
    gw_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM internal_ledger") 
    ld_count = cursor.fetchone()[0]
    
    conn.close()
    
    print(f"Database ready: {gw_count} gateway transactions, {ld_count} ledger entries")
    return True

if __name__ == "__main__":
    setup_database()
    generate_test_data()