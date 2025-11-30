-- main_reconciliation.sql
-- Purpose: Compare gateway transactions vs internal ledger
-- Created: 2023-11-20 by dev@acme.com
-- Modified: 2024-01-15 - added settlement delay calculation
-- Modified: 2024-01-28 - fixed amount difference calculation

-- First attempt - basic matching
/*
SELECT 
    g.gateway_id,
    l.ledger_id,
    g.amount as gateway_amount,
    l.amount as ledger_amount
FROM payment_gateway_transactions g
LEFT JOIN internal_ledger l ON g.gateway_reference = l.gateway_reference
WHERE l.ledger_id IS NULL OR g.amount != l.amount
*/

-- Current version - with all the business rules we've accumulated
WITH gateway_txns AS (
    SELECT 
        gateway_id,
        transaction_date,
        amount,
        customer_id,
        status as gateway_status,
        gateway_reference,
        settlement_date,
        payment_method,
        -- Handle null settlement dates for pending transactions
        CASE 
            WHEN settlement_date IS NULL THEN DATE('now', '+7 days') -- assumption
            ELSE settlement_date 
        END as effective_settlement_date
    FROM payment_gateway_transactions 
    WHERE status != 'failed'  -- Exclude failed transactions
),

ledger_entries AS (
    SELECT 
        ledger_id,
        transaction_date,
        amount,
        customer_id, 
        status as ledger_status,
        gateway_reference,
        reconciled_date,
        account_code,
        notes
    FROM internal_ledger
    WHERE status != 'cancelled'  -- Don't care about cancelled entries
),

-- Main reconciliation logic
recon_base AS (
    SELECT 
        COALESCE(g.gateway_reference, l.gateway_reference) as reference_id,
        g.gateway_id,
        g.amount as gateway_amount,
        g.gateway_status,
        g.transaction_date as gateway_date,
        g.settlement_date,
        g.payment_method,
        
        l.ledger_id,
        l.amount as ledger_amount, 
        l.ledger_status,
        l.transaction_date as ledger_date,
        l.reconciled_date,
        l.account_code,
        l.notes,
        
        -- Reconciliation status (business logic accumulated over time)
        CASE 
            WHEN g.gateway_id IS NULL THEN 'MISSING_IN_GATEWAY'
            WHEN l.ledger_id IS NULL THEN 'MISSING_IN_LEDGER' 
            WHEN ABS(g.amount - l.amount) > 0.02 THEN 'AMOUNT_MISMATCH'  -- was 0.01, changed after rounding issues
            WHEN g.gateway_status != l.ledger_status THEN 'STATUS_MISMATCH'
            WHEN g.settlement_date IS NULL AND l.reconciled_date IS NOT NULL THEN 'SETTLEMENT_PENDING'
            ELSE 'RECONCILED'
        END as reconciliation_status,
        
        -- Amount difference (fixed the rounding issue)
        ROUND(COALESCE(g.amount, 0) - COALESCE(l.amount, 0), 2) as amount_difference,
        
        -- Settlement delays (business wants to track this)
        CASE 
            WHEN g.settlement_date IS NOT NULL AND l.reconciled_date IS NOT NULL THEN
                JULIANDAY(l.reconciled_date) - JULIANDAY(g.settlement_date)
            ELSE NULL
        END as settlement_delay_days,
        
        -- Age of issue for prioritization
        JULIANDAY('now') - JULIANDAY(COALESCE(g.transaction_date, l.transaction_date)) as age_days
        
    FROM gateway_txns g
    FULL OUTER JOIN ledger_entries l ON g.gateway_reference = l.gateway_reference
    -- Exclude test data if possible (we don't have a good flag yet)
    WHERE (g.gateway_id IS NOT NULL OR l.ledger_id IS NOT NULL)
)

SELECT 
    reference_id,
    gateway_id,
    ledger_id,
    gateway_amount,
    ledger_amount,
    amount_difference,
    gateway_status,
    ledger_status, 
    reconciliation_status,
    settlement_delay_days,
    age_days,
    payment_method,
    account_code,
    
    -- Categorize for reporting
    CASE 
        WHEN reconciliation_status = 'AMOUNT_MISMATCH' AND ABS(amount_difference) > 100 THEN 'HIGH_VALUE_MISMATCH'
        WHEN reconciliation_status = 'AMOUNT_MISMATCH' THEN 'LOW_VALUE_MISMATCH' 
        WHEN reconciliation_status = 'MISSING_IN_GATEWAY' AND age_days > 30 THEN 'STALE_MISSING_GATEWAY'
        WHEN reconciliation_status = 'MISSING_IN_LEDGER' AND age_days > 30 THEN 'STALE_MISSING_LEDGER'
        ELSE reconciliation_status
    END as mismatch_category,
    
    -- Priority for manual review
    CASE
        WHEN ABS(amount_difference) > 500 THEN 1
        WHEN reconciliation_status LIKE 'MISSING%' AND age_days > 7 THEN 2  
        WHEN settlement_delay_days > 5 THEN 3
        ELSE 4
    END as review_priority,
    
    -- Notes for investigators
    CASE
        WHEN reconciliation_status = 'AMOUNT_MISMATCH' AND amount_difference > 0 THEN 'Gateway amount higher'
        WHEN reconciliation_status = 'AMOUNT_MISMATCH' AND amount_difference < 0 THEN 'Ledger amount higher'
        ELSE NULL
    END as investigation_notes

FROM recon_base
ORDER BY 
    review_priority ASC,
    ABS(amount_difference) DESC,
    age_days DESC;